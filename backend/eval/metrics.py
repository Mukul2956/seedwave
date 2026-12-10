"""Scores a set of song vectors. Songs by the query's own artist never count as results."""
import numpy as np


def neighbours(q: np.ndarray, gallery: np.ndarray, q_artist, g_artist, k: int) -> np.ndarray:
    sims = q @ gallery.T
    sims[q_artist[:, None] == g_artist[None, :]] = -2
    top = np.argpartition(-sims, k, axis=1)[:, :k]
    return np.take_along_axis(top, np.argsort(-np.take_along_axis(sims, top, 1), axis=1), 1)


def precision(q_label, g_label, top) -> np.ndarray:
    """Per query: the share of results carrying the query's label."""
    return (g_label[top] == q_label[:, None]).mean(1)


def artist_recall(q: np.ndarray, gallery: np.ndarray, q_row, artist, k: int = 10) -> float:
    """How many of the 10 nearest songs are by the same artist. A check on fine detail:
    vectors that only know genre score near zero here."""
    sims = q @ gallery.T
    sims[np.arange(len(q)), q_row] = -2
    top = np.argpartition(-sims, k, axis=1)[:, :k]
    return float((artist[top] == artist[q_row][:, None]).mean())
