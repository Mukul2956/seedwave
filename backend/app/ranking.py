"""Turns a pool of nearest neighbours into a playlist."""
import re
import unicodedata

import numpy as np

POOL = 60
MAX_PER_ARTIST = 2


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold())
    return re.sub(r"[\W_]+", "", "".join(c for c in s if not unicodedata.combining(c)))


def title_key(title: str) -> str:
    """Ignores '(Slowed)', '[feat. X]' and the like, so versions of one song match."""
    return norm(re.sub(r"[\(\[].*?[\)\]]", "", title)) or norm(title)


def unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _rescale(a: np.ndarray) -> np.ndarray:
    lo, hi = a.min(), a.max()
    return (a - lo) / (hi - lo) if hi > lo else np.zeros_like(a)


def rerank(cands: list[dict], vecs: np.ndarray, k: int, diversity: float, seeds: list[dict]) -> list[dict]:
    """Maximal marginal relevance, at most two songs per artist, no repeats of the seed.

    Both terms are rescaled within the pool: text-to-audio cosines sit far lower than
    audio-to-audio ones, so raw values would let the diversity term swamp vibe searches.
    """
    banned = {title_key(s["title"]) for s in seeds}
    seed_ids = {s["id"] for s in seeds}
    if not cands:
        return []
    rel = _rescale(np.array([c["score"] for c in cands]))
    sims = _rescale(vecs @ vecs.T)
    lam = 1 - diversity
    chosen: list[int] = []
    per_artist: dict[str, int] = {}
    used_titles = set(banned)
    open_ = [i for i, c in enumerate(cands) if c["id"] not in seed_ids]
    while open_ and len(chosen) < k:
        crowd = sims[:, chosen].max(1) if chosen else np.zeros(len(cands))
        best = max(open_, key=lambda i: lam * rel[i] - diversity * crowd[i])
        open_.remove(best)
        c = cands[best]
        artist, title = norm(c["lead"]), title_key(c["title"])
        if per_artist.get(artist, 0) >= MAX_PER_ARTIST or title in used_titles:
            continue
        per_artist[artist] = per_artist.get(artist, 0) + 1
        used_titles.add(title)
        chosen.append(best)
    # MMR decides which songs make it; the list itself reads closest-first
    return sorted((cands[i] for i in chosen), key=lambda c: -c["score"])


def slerp(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    """Point t of the way along the arc between two unit vectors."""
    omega = np.arccos(np.clip(a @ b, -1, 1))
    if omega < 1e-4:
        return a
    return (np.sin((1 - t) * omega) * a + np.sin(t * omega) * b) / np.sin(omega)
