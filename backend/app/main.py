import json
import os
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel, Field

from app import audio, itunes
from app.ranking import POOL, norm, rerank, slerp, title_key, unit
from app.store import DATA, MemoryStore, PgStore, load_songs, load_vectors
from app.vibe import find_genres

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class State:
    store = None
    clap = None
    projection: dict[str, np.ndarray] = {}
    aliases: dict[str, str] = {}
    map_json = b""


state = State()
gpu = Lock()  # one CLAP call at a time
recent: OrderedDict[int, tuple[dict, np.ndarray]] = OrderedDict()  # seeds embedded on the fly


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.clap import Clap

    url = os.getenv("DATABASE_URL")
    state.store = PgStore(url) if url else MemoryStore(load_songs(), load_vectors())
    state.projection = dict(np.load(DATA / "projection.npz"))
    state.aliases = json.loads((DATA / "aliases.json").read_text("utf8"))
    state.map_json = (DATA / "map.json").read_bytes()
    state.clap = Clap(str(state.projection["model"]))
    state.clap.embed_text(["warm up"])
    yield


app = FastAPI(title="Seedwave", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=2000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", *filter(None, os.getenv("FRONTEND_ORIGIN", "").split(","))],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class PlaylistIn(BaseModel):
    seeds: list[int] = Field(min_length=1, max_length=4)
    k: int = Field(10, ge=1, le=30)
    diversity: float = Field(0.3, ge=0, le=1)
    mode: str = Field("blend", pattern="^(blend|journey)$")


class VibeIn(BaseModel):
    text: str = Field(min_length=2, max_length=200)
    k: int = Field(10, ge=1, le=30)
    diversity: float = Field(0.3, ge=0, le=1)


def to_sound(clap_vec: np.ndarray) -> np.ndarray:
    p = state.projection
    return unit((clap_vec - p["mean"]) @ p["matrix"]).astype(np.float32)


def text_query(text: str) -> np.ndarray:
    """Subtracting the average prompt removes songs that match any text at all."""
    with gpu:
        v = state.clap.embed_text([text])[0]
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
    wave = audio.decode(data)
    with gpu:
        vec = to_sound(state.clap.embed_audio([wave])[0])
    song["peaks"] = audio.peaks(wave)
    song["x"], song["y"] = place(vec, "sound")
    recent[song_id] = ({**song, "in_catalog": False}, vec)
    if len(recent) > 256:
        recent.popitem(last=False)
    return recent[song_id]


@app.get("/health")
def health():
    return {"ok": True, "songs": state.store.count(), "model": state.clap.name,
            "store": type(state.store).__name__}


@app.get("/map")
def song_map():
    return Response(state.map_json, media_type="application/json")


@app.get("/search")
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


@app.get("/song/{song_id}")
def song(song_id: int):
    return resolve(song_id)[0]


@app.get("/preview/{song_id}")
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


@app.post("/playlist")
def playlist(body: PlaylistIn):
    ids = list(dict.fromkeys(body.seeds))
    resolved = [resolve(i) for i in ids]
    seeds, vecs = [r[0] for r in resolved], [r[1] for r in resolved]
    if body.mode == "journey" and len(seeds) == 2:
        tracks = journey(seeds, vecs[0], vecs[1], body.k)
    else:
        hits, cand = state.store.search("sound", unit(np.mean(vecs, 0)), POOL)
        tracks = rerank(hits, cand, body.k, body.diversity, seeds)
    return {"seeds": seeds, "tracks": tracks}


def journey(seeds: list[dict], a: np.ndarray, b: np.ndarray, k: int) -> list[dict]:
    """k songs stepping from one seed's sound to the other's."""
    ids = {s["id"] for s in seeds}
    titles, per_artist, out = {title_key(s["title"]) for s in seeds}, {}, []
    for step in range(1, k + 1):
        hits, _ = state.store.search("sound", slerp(a, b, step / (k + 1)).astype(np.float32), 40)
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


@app.post("/vibe")
def vibe(body: VibeIn):
    vec = text_query(body.text)
    genres = find_genres(body.text, state.aliases)
    # One genre is a small pond: a deep pool there would reach songs nothing like the words.
    hits, cand = state.store.search("clap", vec, POOL // 2 if genres else POOL, genres)
    tracks = rerank(hits, cand, body.k, body.diversity, [])
    x, y = float(np.median([t["x"] for t in tracks])), float(np.median([t["y"] for t in tracks]))
    return {"text": body.text, "x": x, "y": y, "tracks": tracks}
