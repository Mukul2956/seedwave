"""Phase 3 - turn raw embeddings into everything the app serves.

    python -m pipeline.build

Writes to data/:  songs.jsonl.gz, index.npz (vectors), projection.npz, artists.npz,
language.npz, map.json
and copies map.json into frontend/public so the map loads without the API.
"""
import gzip
import json
import re
import shutil
from collections import defaultdict

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.linear_model import LogisticRegression

from app.clap import Clap
from app.ranking import unit
from app.sound import BUCKETS, KNOWN, credited, features, grams, join, mood_odds, word_logits
from eval.compare_models import contrastive
from pipeline import dataset
from pipeline.genres import ALIASES, GENRES
from pipeline.harvest import DATA

HEAD = dict(artist_weight=0.5, genre_weight=0.5, theme_weight=0.5, keep=1.0)

MOODS = "sad happy calm angry dark dreamy energetic romantic epic nostalgic aggressive chill".split()
THINGS = "piano guitar drums synth vocals strings bass flute choir orchestra beats cowbell".split()


def spread_out(xy: np.ndarray) -> np.ndarray:
    """Scale to -1..1 and open up the middle, where most songs pile up."""
    lo, hi = np.percentile(xy, [0.5, 99.5], axis=0)
    xy = np.clip((xy - lo) / (hi - lo) * 2 - 1, -1.06, 1.06)
    ranks = xy.argsort(0).argsort(0) / (len(xy) - 1) * 2 - 1
    return 0.7 * xy + 0.3 * ranks


def small(v: np.ndarray) -> np.ndarray:
    """Unit vectors as 8-bit integers. Loading them scales each back to length one."""
    return np.round(v / np.abs(v).max(1, keepdims=True) * 127).astype(np.int8)


def learn(x: np.ndarray, d: dataset.Dataset, rows: np.ndarray | None = None, **head) -> dict[str, np.ndarray]:
    """Everything app/sound.py needs, learned from the given rows (all of them by default)."""
    rows = np.arange(len(x)) if rows is None else np.flatnonzero(rows)
    mood = np.where((d.theme == "") & (d.genre == "devotional"), "devotional", d.theme)
    told = rows[mood[rows] != ""]
    fit = lambda a, c: LogisticRegression(C=c, max_iter=600, class_weight="balanced").fit(a, mood[told])
    heard = fit(x[told], 3)

    texts = [grams(d.words[i]) for i in told]
    seen = np.bincount(np.concatenate([at for at, _ in texts]), minlength=BUCKETS)
    idf = (np.log((1 + len(told)) / (1 + seen)) + 1).astype(np.float32)
    read = fit(csr_matrix((np.concatenate([unit(n * idf[at]) for at, n in texts]),
                           np.concatenate([at for at, _ in texts]),
                           np.cumsum([0] + [len(at) for at, _ in texts])), (len(told), BUCKETS)), 5)
    return dict(
        matrix=contrastive(x[rows], d.genre[rows], d.artist[rows], d.theme[rows], **{**HEAD, **head}),
        mood_weights=heard.coef_.T.astype(np.float32), mood_bias=heard.intercept_.astype(np.float32),
        idf=idf, word_weights=read.coef_.T.astype(np.float16), word_bias=read.intercept_.astype(np.float32),
        moods=heard.classes_,
    )


def artist_styles(heard: np.ndarray, rows: list[dict]) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """What each artist usually sounds like, and what each song's artists do, that song left out."""
    by: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(rows):
        for a in credited(r):
            by[a].append(i)
    by = {a: i for a, i in by.items() if len(i) >= KNOWN}
    total = {a: heard[i].sum(0) for a, i in by.items()}
    usual = np.zeros_like(heard)
    for i, r in enumerate(rows):
        known = [a for a in credited(r) if a in by]
        if known:
            usual[i] = np.average([(total[a] - heard[i]) / (len(by[a]) - 1) for a in known], 0,
                                  [min(len(by[a]) - 1, 10) for a in known])
    return dict(names=np.array(list(by)), counts=np.array([len(i) for i in by.values()]),
                vectors=np.array([total[a] / len(i) for a, i in by.items()], np.float16)), usual


def sound_vectors(x: np.ndarray, d: dataset.Dataset, p: dict[str, np.ndarray], told: np.ndarray | None = None):
    """The catalog's vectors, and its artists' styles. Where `told`, a song's known mood is used."""
    heard = unit(x @ p["matrix"])
    artists, usual = artist_styles(heard, d.rows)
    odds = mood_odds(x, np.array([word_logits(t, p) for t in d.words]), p)
    if told is not None:
        for k, m in enumerate(p["moods"]):
            mine = told & (d.theme == m)
            odds[mine] = 0.2 * odds[mine] + 0.8 * np.eye(len(p["moods"]))[k]
    return join(heard, usual, odds), artists


def language_probe(x: np.ndarray, tags: np.ndarray) -> dict[str, np.ndarray]:
    """Tells a language from what the models heard, for songs outside the catalog."""
    names, n = np.unique(tags, return_counts=True)
    keep = np.isin(tags, [t for t, c in zip(names, n) if c >= 30 and not t.endswith("~")])
    fit = LogisticRegression(C=20, max_iter=400, class_weight="balanced").fit(x[keep], tags[keep])
    return dict(codes=fit.classes_, weights=fit.coef_.T.astype(np.float32), bias=fit.intercept_.astype(np.float32))


def aliases(have: set[str]) -> dict[str, str]:
    out = {}
    for g in have:
        for a in [GENRES[g]["name"], *ALIASES.get(g, "").split(";")]:
            if a := " ".join(re.sub(r"[^\w&]+", " ", a.lower()).split()):
                out[a] = g
    return out


def main():
    import umap

    d = dataset.load()
    rows, clap, genre = d.rows, d.clap, d.genre
    centres = dataset.centres(d)
    x = features(clap, d.effnet, centres)
    projection = learn(x, d)
    sound, artists = sound_vectors(x, d, projection, told=d.theme != "")
    np.savez(DATA / "artists.npz", **artists)
    for r, tag in zip(rows, d.language):
        r["language"] = str(tag)
        del r["bright"], r["loud"]
    np.savez(DATA / "language.npz", **language_probe(x, d.language))

    model = Clap()
    prompts = [f"{m} {t}" for m in MOODS for t in THINGS] + [f"{g['name']} music" for g in GENRES.values()]
    text_mean = np.mean([model.embed_text(p) for p in prompts], 0)
    (DATA / "aliases.json").write_text(json.dumps(aliases(set(genre.tolist()))), "utf8")
    np.savez(DATA / "projection.npz", text_mean=text_mean, **projection, **centres)

    xy = spread_out(umap.UMAP(n_neighbors=30, min_dist=0.25, spread=1.4, metric="cosine", random_state=42).fit_transform(sound))
    for r, (x, y) in zip(rows, xy):
        r["x"], r["y"] = round(float(x), 4), round(float(y), 4)

    np.savez(DATA / "index.npz", ids=np.array([r["id"] for r in rows]),
             clap=small(clap), sound=small(sound))
    with gzip.open(DATA / "songs.jsonl.gz", "wt", encoding="utf8") as f:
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
    public = DATA.parents[1] / "frontend" / "public"
    public.mkdir(exist_ok=True)
    shutil.copy(DATA / "map.json", public / "map.json")
    print(f"{len(rows)} songs, {len(keys)} genres, sound {sound.shape}")


if __name__ == "__main__":
    main()
