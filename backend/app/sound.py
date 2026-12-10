"""The vector two songs are compared by.

A 30-second preview can land on an unusual part of a song: Apple's clip of "Tu Jaane Na", a
love song, is all drums. So what the models hear is joined by two other clues:

    the artist   what this song's artists usually sound like
    the mood     the odds that it is a love, sad, party or devotional song, judged from the
                 sound and from the words in its title, album and artist names
"""
import re
from zlib import crc32

import numpy as np

from app.ranking import split_artists, unit

ARTIST, MOOD = 1, 1  # how much each clue counts, where the sound itself counts 1
KNOWN = 4  # songs an artist needs before we say what they usually sound like
BUCKETS = 1 << 16


def features(clap: np.ndarray, effnet: np.ndarray, p: dict[str, np.ndarray]) -> np.ndarray:
    """What both models heard, side by side with equal say. The projection starts from this."""
    return unit(np.concatenate([unit(clap - p["clap_mean"]), unit(effnet - p["effnet_mean"])], -1)).astype(np.float32)


def words(title: str, album: str, artist: str) -> str:
    return f"{title} | {album} | {artist}".casefold()


def grams(text: str) -> tuple[np.ndarray, np.ndarray]:
    """Letter groups in a text, as bucket numbers, and how much each counts. Spelling varies
    too much between releases ("Ishq", "Ishk", "Ishqa") to go by whole words."""
    tally: dict[int, int] = {}
    for w in re.findall(r"\S+", text):
        w = f" {w} "
        for n in range(2, 6):
            for i in range(len(w) - n + 1):
                b = crc32(w[i : i + n].encode()) % BUCKETS
                tally[b] = tally.get(b, 0) + 1
    return np.fromiter(tally, np.int64), 1 + np.log(np.fromiter(tally.values(), np.float32))


def word_logits(text: str, p: dict[str, np.ndarray]) -> np.ndarray:
    at, n = grams(text)
    return unit(n * p["idf"][at]) @ p["word_weights"][at] + p["word_bias"] if len(at) else p["word_bias"]


def softmax(x: np.ndarray) -> np.ndarray:
    x = np.exp(x - x.max(-1, keepdims=True))
    return x / x.sum(-1, keepdims=True)


def mood_odds(x: np.ndarray, logits: np.ndarray, p: dict[str, np.ndarray]) -> np.ndarray:
    """One column per mood, from a song's features and its word_logits."""
    return softmax(x @ p["mood_weights"] + p["mood_bias"] + logits)


def join(heard: np.ndarray, usual: np.ndarray, odds: np.ndarray) -> np.ndarray:
    return unit(np.concatenate([unit(heard + ARTIST * unit(usual)), np.sqrt(MOOD * odds)], -1)).astype(np.float32)


def credited(song: dict) -> list[str]:
    return list(dict.fromkeys([*split_artists(song["artist"]), song["lead"].casefold()]))


class Ear:
    """Turns a song from outside the catalog into a vector."""

    def __init__(self, projection: dict[str, np.ndarray], artists: dict[str, np.ndarray]):
        self.p = projection
        self.usual = {str(n): (v, min(int(c), 10)) for n, v, c in
                      zip(artists["names"], artists["vectors"].astype(np.float32), artists["counts"])}

    def features(self, clap: np.ndarray, effnet: np.ndarray) -> np.ndarray:
        return features(clap, effnet, self.p)

    def vector(self, x: np.ndarray, song: dict) -> np.ndarray:
        heard = unit(x @ self.p["matrix"])
        known = [self.usual[a] for a in credited(song) if a in self.usual]
        usual = np.average([v for v, _ in known], 0, [n for _, n in known]) if known else np.zeros_like(heard)
        logits = word_logits(words(song["title"], song["album"], song["artist"]), self.p)
        return join(heard, usual, mood_odds(x, logits, self.p))
