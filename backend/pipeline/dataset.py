"""Everything heard so far, as arrays ready for training and scoring."""
import json
from dataclasses import dataclass

import numpy as np

from app.ranking import unit
from app.sound import words
from pipeline.embed import MODEL
from pipeline.harvest import THEMES
from pipeline.language import CODES, label
from pipeline.raw import load_raw
from pipeline.themes import song_themes


@dataclass
class Dataset:
    rows: list[dict]
    clap: np.ndarray
    effnet: np.ndarray
    genre: np.ndarray
    apple: np.ndarray
    artist: np.ndarray
    language: np.ndarray
    theme: np.ndarray  # "" where unknown
    words: list[str]


def load() -> Dataset:
    rows, v = load_raw((MODEL, "language", "effnet", "voice"))
    lines = [json.loads(l) for l in THEMES.read_text("utf8").splitlines()]
    themes = song_themes(lines)
    col = lambda k: np.array([r[k] for r in rows])
    language = np.array(label(rows, v["language"], CODES, v["voice"][:, 0].astype(np.float32)))
    genre = col("genre")
    # Bollywood albums and singers stray into other languages. Those songs are not Bollywood.
    for code, g in dict(en="pop", ta="tamil", te="telugu", pa="punjabi", es="latin", **{"or": "odia"}).items():
        genre[(genre == "bollywood") & (np.char.rstrip(language, "~") == code)] = g
    for r, g in zip(rows, genre):
        r["genre"] = str(g)
    theme_albums = {x["album"] for x in lines}
    return Dataset(
        rows=rows, clap=unit(v[MODEL].astype(np.float32)), effnet=v["effnet"].astype(np.float32),
        genre=genre, apple=col("apple_genre"), artist=col("lead"),
        language=language,
        theme=np.array([themes.get(r["id"], "") for r in rows]),
        # Without the album names the moods were read from: those would give the answer away.
        words=[words(r["title"], "" if r["album"] in theme_albums else r["album"], r["artist"]) for r in rows],
    )


def centres(d: Dataset, train: np.ndarray | None = None) -> dict[str, np.ndarray]:
    t = slice(None) if train is None else train
    return dict(clap_mean=d.clap[t].mean(0), effnet_mean=d.effnet[t].mean(0))
