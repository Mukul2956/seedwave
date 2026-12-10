"""Phase 3 - turn raw embeddings into everything the app serves.

    python -m pipeline.build

Writes to data/:  songs.jsonl, index.npz (vectors), projection.npz, map.json
and copies map.json into frontend/public so the map loads without the API.
"""
import json
import re
import shutil

import numpy as np

from app.clap import Clap
from app.ranking import unit
from eval.compare_models import contrastive
from pipeline.embed import MODEL, MODELS
from pipeline.genres import ALIASES, GENRES
from pipeline.harvest import DATA
from pipeline.raw import load_raw

HEAD = dict(artist_weight=0.5, keep=1.0)

MOODS = "sad happy calm angry dark dreamy energetic romantic epic nostalgic aggressive chill".split()
THINGS = "piano guitar drums synth vocals strings bass flute choir orchestra beats cowbell".split()


def spread_out(xy: np.ndarray) -> np.ndarray:
    """Scale to -1..1 and open up the middle, where most songs pile up."""
    lo, hi = np.percentile(xy, [0.5, 99.5], axis=0)
    xy = np.clip((xy - lo) / (hi - lo) * 2 - 1, -1.06, 1.06)
    ranks = xy.argsort(0).argsort(0) / (len(xy) - 1) * 2 - 1
    return 0.7 * xy + 0.3 * ranks


def aliases(have: set[str]) -> dict[str, str]:
    out = {}
    for g in have:
        for a in [GENRES[g]["name"], *ALIASES.get(g, "").split(";")]:
            if a := " ".join(re.sub(r"[^\w&]+", " ", a.lower()).split()):
                out[a] = g
    return out


def main():
    import umap

    rows, vecs = load_raw((MODEL,))
    clap = unit(vecs[MODEL].astype(np.float32))
    genre = np.array([r["genre"] for r in rows])
    artist = np.array([r["lead"] for r in rows])

    mean, matrix = contrastive(clap, genre, artist, **HEAD)
    sound = unit((clap - mean) @ matrix).astype(np.float32)

    model = Clap(MODELS[MODEL])
    prompts = [f"{m} {t}" for m in MOODS for t in THINGS] + [f"{g['name']} music" for g in GENRES.values()]
    text_mean = model.embed_text(prompts).mean(0)
    (DATA / "aliases.json").write_text(json.dumps(aliases(set(genre.tolist()))), "utf8")
    np.savez(DATA / "projection.npz", mean=mean, matrix=matrix, text_mean=text_mean, model=MODELS[MODEL])

    xy = spread_out(umap.UMAP(n_neighbors=30, min_dist=0.25, spread=1.4, metric="cosine", random_state=42).fit_transform(sound))
    for r, (x, y) in zip(rows, xy):
        r["x"], r["y"] = round(float(x), 4), round(float(y), 4)

    np.savez(DATA / "index.npz", ids=np.array([r["id"] for r in rows]),
             clap=clap.astype(np.float16), sound=sound.astype(np.float16))
    with (DATA / "songs.jsonl").open("w", encoding="utf8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)

    keys = [g for g in GENRES if (genre == g).any()]
    genres = []
    for g in keys:
        pts = xy[genre == g]
        mid = np.median(pts, 0)
        home = pts[np.linalg.norm(pts - mid, axis=1).argsort()[: max(5, len(pts) // 4)]].mean(0)
        genres.append(dict(key=g, name=GENRES[g]["name"], n=len(pts), x=round(float(home[0]), 3), y=round(float(home[1]), 3)))
    out = dict(
        genres=sorted(genres, key=lambda g: -g["n"]),
        **{k: [r[k] for r in rows] for k in ("id", "x", "y", "title", "artist", "cover")},
    )
    at = {g["key"]: i for i, g in enumerate(out["genres"])}
    out["genre"] = [at[r["genre"]] for r in rows]
    (DATA / "map.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf8")
    public = DATA.parent / "frontend" / "public"
    public.mkdir(exist_ok=True)
    shutil.copy(DATA / "map.json", public / "map.json")
    print(f"{len(rows)} songs, {len(keys)} genres, sound {sound.shape}")


if __name__ == "__main__":
    main()
