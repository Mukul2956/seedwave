import json
import os
from collections import OrderedDict
from contextlib import asynccontextmanager
from itertools import zip_longest
from pathlib import Path
from threading import Lock

import numpy as np
from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel, Field

from app import audio, itunes, mood
from app.language import NAMES, Guesser, named_in
from app.ranking import POOL, SEARCH, norm, rerank, slerp, title_key, unit
from app.sound import Ear
from app.store import DATA, MemoryStore, PgStore, load_songs, load_vectors
from app.vibe import find_genres

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class State:
    store = None
    clap = None
    mood = None
    ear = None
    guesser = None
    projection: dict[str, np.ndarray] = {}
    aliases: dict[str, str] = {}


LEAN = 1 / 3  # how far a blend moves from each song towards the other

state = State()
listening = Lock()  # one song at a time
recent: OrderedDict[int, tuple[dict, np.ndarray]] = OrderedDict()  # seeds embedded on the fly


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.clap import Clap
    from app.mood import Mood

    url = os.getenv("DATABASE_URL")
    songs = load_songs()
    state.store = PgStore(url) if url else MemoryStore(songs, load_vectors())
    state.guesser = Guesser(songs, dict(np.load(DATA / "language.npz")))
    state.projection = dict(np.load(DATA / "projection.npz"))
    state.ear = Ear(state.projection, dict(np.load(DATA / "artists.npz")))
    state.aliases = json.loads((DATA / "aliases.json").read_text("utf8"))
    state.clap, state.mood = Clap(), Mood()
    yield


app = FastAPI(title="Seedwave", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=2000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # deployed, the site and the API share a domain
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

api = APIRouter(prefix="/api")


class PlaylistIn(BaseModel):
    seeds: list[int] = Field(min_length=1, max_length=4)
    k: int = Field(10, ge=1, le=30)
    diversity: float = Field(0.3, ge=0, le=1)
    mode: str = Field("blend", pattern="^(blend|journey)$")
    any_language: bool = False


class VibeIn(BaseModel):
    text: str = Field(min_length=2, max_length=200)
    k: int = Field(10, ge=1, le=30)
    diversity: float = Field(0.3, ge=0, le=1)


def text_query(text: str) -> np.ndarray:
    """Subtracting the average prompt removes songs that match any text at all."""
    with listening:
        v = state.clap.embed_text(text)
    return unit(v - state.projection["text_mean"]).astype(np.float32)


def place(vec: np.ndarray, column: str) -> tuple[float, float]:
    """Map position for something not in the catalog: the middle of its nearest songs."""
    hits, _ = state.store.search(column, vec, 5)
    return float(np.median([h["x"] for h in hits])), float(np.median([h["y"] for h in hits]))


def resolve(song_id: int) -> tuple[dict, np.ndarray]:
    """A seed and its sound vector, listening to it first if it is not in the catalog."""
    song = state.store.get(song_id)
    if song:
        return {**song, "in_catalog": True}, state.store.vector("sound", song_id)
    if song_id in recent:
        recent.move_to_end(song_id)
        return recent[song_id]
    try:
        song = itunes.lookup(song_id)
        if not song:
            raise HTTPException(404, "That song has no preview to listen to.")
        data = itunes.audio(song["preview"])
    except itunes.AppleBusy:
        raise HTTPException(503, "Apple's music search is busy. Try again in a minute.")
    wave, low = audio.decode(data), audio.decode(data, mood.SR)
    with listening:
        heard = state.ear.features(state.clap.embed_audio(wave), state.mood.listen(low)["effnet"])
    vec = state.ear.vector(heard, song)
    song["language"] = state.guesser.guess(heard, song["artist"], song.pop("apple_genre"))
    song["peaks"] = audio.peaks(wave)
    song["x"], song["y"] = place(vec, "sound")
    recent[song_id] = ({**song, "in_catalog": False}, vec)
    if len(recent) > 256:
        recent.popitem(last=False)
    return recent[song_id]


@api.get("/health")
def health():
    return {"ok": True, "songs": state.store.count(), "model": state.clap.name,
            "store": type(state.store).__name__}


@api.get("/search")
def search(q: str = Query(min_length=1, max_length=100), n: int = Query(8, ge=1, le=20)):
    found = [{**s, "in_catalog": True} for s in state.store.find(q, n)]
    try:
        have = {s["id"] for s in found} | {(norm(s["artist"]), title_key(s["title"])) for s in found}
        for s in itunes.search(q, 15) if len(q) > 2 else []:
            key = (norm(s["artist"]), title_key(s["title"]))
            if s["id"] in have or key in have:
                continue
            have |= {s["id"], key}
            found.append({**s, "in_catalog": state.store.get(s["id"]) is not None})
    except itunes.AppleBusy:
        pass  # catalog results still stand
    return found[: n + 6]


@api.get("/song/{song_id}")
def song(song_id: int):
    return resolve(song_id)[0]


@api.get("/preview/{song_id}")
def preview(song_id: int):
    s = state.store.get(song_id)
    if not s:
        try:
            s = itunes.lookup(song_id)
        except itunes.AppleBusy:
            raise HTTPException(503, "Apple's music search is busy. Try again in a minute.")
    if not s:
        raise HTTPException(404, "No preview for that song.")
    return {"url": s["preview"]}


@api.post("/playlist")
def playlist(body: PlaylistIn):
    ids = list(dict.fromkeys(body.seeds))
    resolved = [resolve(i) for i in ids]
    seeds, vecs = [r[0] for r in resolved], [r[1] for r in resolved]

    def find(any_language: bool) -> list[dict]:
        if body.mode == "journey" and len(seeds) == 2:
            return journey(seeds, vecs[0], vecs[1], body.k, [] if any_language else languages)
        return blend(seeds, vecs, body.k, body.diversity, any_language)

    languages = spoken(seeds)
    tracks = find(body.any_language)
    only = bool(languages) and not body.any_language
    if only and len(tracks) < body.k:  # a language we have too few songs in
        have = {t["id"] for t in tracks}
        only, tracks = False, tracks + [t for t in find(True) if t["id"] not in have][: body.k - len(tracks)]
    names = list(dict.fromkeys(NAMES.get(s["language"].rstrip("~"), "") for s in seeds)) if languages else []
    return {"seeds": seeds, "tracks": tracks, "language": {"names": names, "only": only} if all(names) and names else None}


def spoken(seeds: list[dict]) -> list[str]:
    """Language tags a playlist may use: those of its seeds. Empty when a seed has no words."""
    tags: set[str] = set()
    for s in seeds:
        code = s["language"].rstrip("~")
        if not code:
            return []
        tags.add(code)
        if code == "en":
            tags |= {"en~", ""}  # so dance music can still have songs without words
        elif s["language"] != code:
            tags.add(code + "~")
    return sorted(tags)


def blend(seeds: list[dict], vecs: list[np.ndarray], k: int, diversity: float, any_language: bool) -> list[dict]:
    """The songs nearest one seed, or an equal share for each of several, in its own language
    and leaning towards the others.

    Not the point midway between them: for a party song and a hymn, what sits there is neither.
    """
    shares: list[list[dict]] = []
    for i, (seed, vec) in enumerate(zip(seeds, vecs)):
        others = vecs[:i] + vecs[i + 1 :]
        point = slerp(vec, unit(np.mean(others, 0)), LEAN).astype(np.float32) if others else vec
        hits, cand = state.store.search("sound", point, SEARCH, language=[] if any_language else spoken([seed]))
        n = k // len(seeds) + (i < k % len(seeds))
        shares.append(rerank(hits, cand, n, diversity, seeds, taken=sum(shares, [])))
    return [t for turn in zip_longest(*shares) for t in turn if t]


def journey(seeds: list[dict], a: np.ndarray, b: np.ndarray, k: int, languages: list[str]) -> list[dict]:
    """k songs stepping from one seed's sound to the other's."""
    ids = {s["id"] for s in seeds}
    titles, per_artist, out = {title_key(s["title"]) for s in seeds}, {}, []
    for step in range(1, k + 1):
        hits, _ = state.store.search("sound", slerp(a, b, step / (k + 1)).astype(np.float32), 40, language=languages)
        for h in hits:
            artist, title = norm(h["lead"]), title_key(h["title"])
            if h["id"] in ids or title in titles or per_artist.get(artist, 0) >= 2:
                continue
            ids.add(h["id"])
            titles.add(title)
            per_artist[artist] = per_artist.get(artist, 0) + 1
            out.append(h)
            break
    return out


@api.post("/vibe")
def vibe(body: VibeIn):
    vec = text_query(body.text)
    genres, languages = find_genres(body.text, state.aliases), named_in(body.text)
    for only in ({"genre": genres, "language": languages}, {"language": languages}, {"genre": genres}, {}):
        # One genre is a small pond: a deep pool there would reach songs nothing like the words.
        hits, cand = state.store.search("clap", vec, SEARCH, **only)
        if len(hits) >= body.k:
            break
    tracks = rerank(hits, cand, body.k, body.diversity, [], POOL // 2 if only.get("genre") else POOL)
    x, y = float(np.median([t["x"] for t in tracks])), float(np.median([t["y"] for t in tracks]))
    return {"text": body.text, "x": x, "y": y, "tracks": tracks}


app.include_router(api)
