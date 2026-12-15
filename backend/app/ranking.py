"""Turns a pool of nearest neighbours into a playlist."""
import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

import numpy as np

SEARCH = 400  # songs looked at
POOL = 40  # songs a playlist is picked from
MAX_PER_ARTIST = 2  # as the first name on a song
MAX_PER_CREDIT = 3  # anywhere on a song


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


def split_artists(name: str) -> list[str]:
    return [p.strip().casefold() for p in re.split(r",|&|\bfeat\.?|\bft\.?|\bx\b|\bwith\b", name) if p.strip()]


def shortlist(cands: list[dict], seeds: list[dict], n: int) -> list[int]:
    """The n closest that could share a playlist's pool: no repeats of a seed, and a few songs
    per artist, or one with a long back catalog would fill the pool alone."""
    seed_ids, seen = {s["id"] for s in seeds}, {title_key(s["title"]) for s in seeds}
    per_artist: dict[str, int] = {}
    out = []
    for i, c in enumerate(cands):
        artist, title = norm(c["lead"]), title_key(c["title"])
        if c["id"] in seed_ids or title in seen or per_artist.get(artist, 0) > MAX_PER_ARTIST:
            continue
        per_artist[artist] = per_artist.get(artist, 0) + 1
        seen.add(title)
        out.append(i)
        if len(out) == n:
            break
    return out


def rerank(cands: list[dict], vecs: np.ndarray, k: int, diversity: float, seeds: list[dict],
           pool: int = POOL, taken: Sequence[dict] = (), beside: np.ndarray | None = None) -> list[dict]:
    """Maximal marginal relevance over the closest songs, with limits per artist. `taken` is
    what the playlist already holds: no repeats of it, and it counts towards the limits.
    `beside` holds the vectors of the songs these join, which variety is measured against too.

    Both terms are rescaled within the pool: text-to-audio cosines sit far lower than
    audio-to-audio ones, so raw values would let the diversity term swamp vibe searches.
    """
    keep = shortlist(cands, [*seeds, *taken], pool)
    if not keep:
        return []
    cands, vecs = [cands[i] for i in keep], vecs[keep]
    rel = _rescale(np.array([c["score"] for c in cands]))
    sims = _rescale(vecs @ np.vstack([vecs, *([beside] if beside is not None else [])]).T)
    lam = 1 - diversity
    chosen: list[int] = []
    joined = list(range(len(cands), sims.shape[1]))
    leads = Counter(norm(t["lead"]) for t in taken)
    credits = Counter(a for t in taken for a in split_artists(t["artist"]))
    open_ = list(range(len(cands)))
    while open_ and len(chosen) < k:
        crowd = sims[:, chosen + joined].max(1) if chosen or joined else np.zeros(len(cands))
        best = max(open_, key=lambda i: lam * rel[i] - diversity * crowd[i])
        open_.remove(best)
        c = cands[best]
        lead, names = norm(c["lead"]), split_artists(c["artist"])
        if leads[lead] >= MAX_PER_ARTIST or any(credits[a] >= MAX_PER_CREDIT for a in names):
            continue
        leads[lead] += 1
        credits.update(names)
        chosen.append(best)
    # MMR decides which songs make it; the list itself reads closest-first
    return sorted((cands[i] for i in chosen), key=lambda c: -c["score"])


def slerp(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    """Point t of the way along the arc between two unit vectors."""
    omega = np.arccos(np.clip(a @ b, -1, 1))
    if omega < 1e-4:
        return a
    return (np.sin((1 - t) * omega) * a + np.sin(t * omega) * b) / np.sin(omega)
