"""Scores a set of song vectors. Songs by the query's own artist never count as results."""
import numpy as np


def nearest(q: np.ndarray, gallery: np.ndarray, k: int, skip, chunk: int = 1000) -> np.ndarray:
    """The k nearest rows for each query, closest first. skip(a, b) says what queries a to b
    may not find. In chunks, as all the similarities at once would need gigabytes."""
    out = []
    for a in range(0, len(q), chunk):
        b = min(a + chunk, len(q))
        sims = q[a:b] @ gallery.T
        sims[skip(a, b)] = -2
        top = np.argpartition(-sims, k, axis=1)[:, :k]
        out.append(np.take_along_axis(top, np.argsort(-np.take_along_axis(sims, top, 1), axis=1), 1))
    return np.concatenate(out) if out else np.zeros((0, k), int)


def neighbours(q: np.ndarray, gallery: np.ndarray, q_artist, g_artist, k: int) -> np.ndarray:
    return nearest(q, gallery, k, lambda a, b: q_artist[a:b, None] == g_artist[None, :])


def precision(q_label, g_label, top) -> np.ndarray:
    """Per query: the share of results carrying the query's label."""
    return (g_label[top] == q_label[:, None]).mean(1)


def artist_recall(q: np.ndarray, gallery: np.ndarray, q_row, artist, k: int = 10) -> float:
    """How many of the 10 nearest songs are by the same artist. A check on fine detail:
    vectors that only know genre score near zero here."""
    top = nearest(q, gallery, k, lambda a, b: (np.arange(b - a), q_row[a:b]))
    return float((artist[top] == artist[q_row][:, None]).mean())
