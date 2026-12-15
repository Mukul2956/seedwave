import json
import os
from collections import Counter, OrderedDict
from contextlib import asynccontextmanager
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
from app.ranking import MAX_PER_ARTIST, POOL, SEARCH, norm, rerank, slerp, title_key, unit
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
PULL = 1 / 2  # how far a playlist moves towards the songs given a thumbs up
VIBE_PULL = 1 / 3  # less for text: songs sit far closer to each other than to words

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


class Asked(BaseModel):
    k: int = Field(10, ge=1, le=30)
    diversity: float = Field(0.3, ge=0, le=1)
    # The listener's thumbs, and the list so far with a null for each place to fill.
    liked: list[int] = Field([], max_length=30)
    disliked: list[int] = Field([], max_length=200)
    keep: list[int | None] = Field([], max_length=30)


class PlaylistIn(Asked):
    seeds: list[int] = Field(min_length=1, max_length=4)
    mode: str = Field("blend", pattern="^(blend|journey)$")
    any_language: bool = False


class VibeIn(Asked):
    text: str = Field(min_length=2, max_length=200)


class Draft:
    """A playlist being filled: k places, some already taken, and what the thumbs say."""

    def __init__(self, body: Asked, seeds: list[dict], column: str):
        self.column, self.diversity, self.seeds = column, body.diversity, seeds
        known = {i: state.store.get(i) for i in {*body.liked, *body.disliked, *body.keep} - {None}}
        self.out = [*seeds, *(known[i] for i in body.disliked if known[i])]  # must not appear
        barred = {s["id"] for s in self.out}
        self.liked = {i: known[i] for i in body.liked if known[i] and i not in barred}
        self.slots: list[dict | None] = [None] * body.k
        for at, i in enumerate(body.keep[: body.k]):
            if i is not None and known[i] and i not in barred:
                self.slots[at] = known[i]
                barred.add(i)

    def vec(self, song: dict) -> np.ndarray:
        return state.store.vector(self.column, song["id"])

    def homeless(self) -> list[dict]:
        """Liked songs without a place, which happens when the kind of playlist changes."""
        have = {s["id"] for s in self.slots if s}
        return [s for i, s in self.liked.items() if i not in have]

    def fill(self, places: range, point: np.ndarray, pull: float, pool: int = POOL, **only: list[str]) -> None:
        """Fills the gaps among `places` with songs near `point`, or between it and the liked ones there."""
        here = [(at, self.slots[at]) for at in places if self.slots[at]]
        loved = [self.vec(s) for _, s in here if s["id"] in self.liked]
        if loved:
            point = slerp(point, unit(np.mean(loved, 0)), pull).astype(np.float32)
        gaps = [at for at in places if not self.slots[at]]
        for at, s in here:
            self.slots[at] = {**s, "score": float(self.vec(s) @ point)}
        if not gaps:
            return
        hits, cand = state.store.search(self.column, point, SEARCH, **only)
        beside = np.array([self.vec(s) for _, s in here]) if here else None
        found = rerank(hits, cand, len(gaps), self.diversity, self.out, pool,
                       taken=[s for s in self.slots if s], beside=beside)
        for at, s in zip(gaps, found):
            self.slots[at] = s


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

    draft = Draft(body, seeds, "sound")
    walk = body.mode == "journey" and len(seeds) == 2
    languages = spoken(seeds)
    for anything in (True,) if body.any_language else (False, True):
        if walk:
            journey(draft, *vecs, [] if anything else languages)
        else:
            blend(draft, vecs, anything)
        if all(draft.slots):
            break  # otherwise it is a language we have too few songs in
    tracks = [s for s in draft.slots if s]
    only = not body.any_language and bool(languages) and all(t["language"] in languages for t in tracks)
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


def blend(draft: Draft, vecs: list[np.ndarray], any_language: bool) -> None:
    """The songs nearest one seed, or every other place for each of two, in its own language
    and leaning towards the other.

    Not the point midway between them: for a party song and a hymn, what sits there is neither.
    """
    n = len(vecs)
    allowed = [[] if any_language else spoken([s]) for s in draft.seeds]
    places = [range(i, len(draft.slots), n) for i in range(n)]
    for song in draft.homeless():
        for i in np.argsort([-(draft.vec(song) @ v) for v in vecs]):
            free = [at for at in places[i] if not draft.slots[at]]
            if free and (not allowed[i] or song["language"] in allowed[i]):
                draft.slots[free[0]] = song
                break
    for i, vec in enumerate(vecs):
        others = vecs[:i] + vecs[i + 1 :]
        point = slerp(vec, unit(np.mean(others, 0)), LEAN).astype(np.float32) if others else vec
        draft.fill(places[i], point, PULL, language=allowed[i])


def journey(draft: Draft, a: np.ndarray, b: np.ndarray, languages: list[str]) -> None:
    """Steps from one seed's sound to the other's, by way of any liked songs."""
    k = len(draft.slots)
    for song in draft.homeless():
        free = [at for at in range(k) if not draft.slots[at]]
        if free and (not languages or song["language"] in languages):
            draft.slots[max(free, key=lambda at: slerp(a, b, (at + 1) / (k + 1)) @ draft.vec(song))] = song
    stops = [(-1, a), *((at, draft.vec(s)) for at, s in enumerate(draft.slots) if s and s["id"] in draft.liked), (k, b)]
    for (start, va), (end, vb) in zip(stops, stops[1:]):
        for at in range(start + 1, min(end + 1, k)):
            point = slerp(va, vb, (at - start) / (end - start)).astype(np.float32)
            if draft.slots[at]:
                draft.slots[at] = {**draft.slots[at], "score": float(draft.vec(draft.slots[at]) @ point)}
                continue
            hits, _ = state.store.search("sound", point, SEARCH, language=languages)
            taken = [s for s in draft.slots if s]
            ids, titles = ({f(s) for s in draft.out + taken} for f in (lambda s: s["id"], lambda s: title_key(s["title"])))
            leads = Counter(norm(s["lead"]) for s in taken)
            draft.slots[at] = next((h for h in hits if h["id"] not in ids and title_key(h["title"]) not in titles
                                    and leads[norm(h["lead"])] < MAX_PER_ARTIST), None)


@api.post("/vibe")
def vibe(body: VibeIn):
    vec = text_query(body.text)
    genres, languages = find_genres(body.text, state.aliases), named_in(body.text)
    for only in ({"genre": genres, "language": languages}, {"language": languages}, {"genre": genres}, {}):
        draft = Draft(body, [], "clap")
        for at, song in zip([at for at, s in enumerate(draft.slots) if not s], draft.homeless()):
            draft.slots[at] = song
        # One genre is a small pond: a deep pool there would reach songs nothing like the words.
        draft.fill(range(body.k), vec, VIBE_PULL, POOL // 2 if only.get("genre") else POOL, **only)
        if all(draft.slots):
            break
    tracks = [s for s in draft.slots if s]
    x, y = float(np.median([t["x"] for t in tracks])), float(np.median([t["y"] for t in tracks]))
    return {"text": body.text, "x": x, "y": y, "tracks": tracks}


app.include_router(api)
