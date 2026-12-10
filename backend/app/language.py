"""Which language a song is in.

Catalog songs were labelled ahead of time by Whisper (pipeline/language.py). Whisper is too
big to host, so a song from outside the catalog gets an estimate instead, from three clues:
what CLAP and the mood model heard, Apple's genre for it, and the languages its artists sing
in across the catalog.

    "hi"   Hindi
    "hi~"  a Hindi song, but nobody sings in the preview
    ""     no words, or no telling
"""
import re

import numpy as np

from app.ranking import split_artists

NAMES = {
    "en": "English", "hi": "Hindi", "pa": "Punjabi", "ta": "Tamil", "te": "Telugu", "ml": "Malayalam", "kn": "Kannada",
    "bn": "Bengali", "mr": "Marathi", "gu": "Gujarati", "or": "Odia", "ko": "Korean", "ja": "Japanese", "es": "Spanish",
    "pt": "Portuguese", "yo": "Yoruba", "de": "German", "fr": "French", "it": "Italian", "ru": "Russian", "zh": "Chinese",
}
# Not French or Italian: "french house" is a genre.
SEARCHABLE = ["en", "hi", "pa", "ta", "te", "ml", "kn", "bn", "mr", "or", "ko", "ja", "es"]
WORDS = {NAMES[c].lower(): c for c in SEARCHABLE} | {"oriya": "or", "bangla": "bn", "urdu": "hi"}


def named_in(text: str) -> list[str]:
    """Languages a vibe search asks for."""
    return list(dict.fromkeys(WORDS[w] for w in re.findall(r"\w+", text.lower()) if w in WORDS))


def learn_clues(songs: list[dict], codes: list[str]) -> tuple[dict, dict]:
    """How often each artist, and each Apple genre, comes with each language."""
    at = {c: i for i, c in enumerate(codes)}
    artists: dict[str, np.ndarray] = {}
    genres: dict[str, np.ndarray] = {}
    for s in songs:
        i = at.get(s["language"].rstrip("~"))
        if i is None:
            continue
        for d, keys in ((artists, set(split_artists(s["artist"]))), (genres, {s["apple_genre"]})):
            for k in keys:
                d.setdefault(k, np.zeros(len(codes)))[i] += 1
    return artists, genres


class Guesser:
    """`probe` holds a logistic regression from the two models' vectors to a language."""

    def __init__(self, songs: list[dict], probe: dict[str, np.ndarray]):
        self.codes = [str(c) for c in probe["codes"]]
        self.weights, self.bias = probe["weights"], probe["bias"]
        self.artists, self.genres = learn_clues(songs, self.codes)

    def probs(self, features: np.ndarray, artist: str, apple_genre: str) -> np.ndarray:
        heard = features @ self.weights + self.bias
        heard = np.exp(heard - heard.max())
        prior = np.ones(len(self.codes)) / len(self.codes)
        if apple_genre in self.genres:
            n = self.genres[apple_genre]
            prior = (n + prior) / (n.sum() + 1)
        sung = [self.artists[a] for a in split_artists(artist) if a in self.artists]
        if sung:
            n = np.sum([a / a.sum() * min(a.sum(), 8) for a in sung], 0)
            prior = (n + 2 * prior) / (n.sum() + 2)
        p = heard / heard.sum() * prior
        return p / p.sum()

    def guess(self, features: np.ndarray, artist: str, apple_genre: str) -> str:
        return self.codes[int(self.probs(features, artist, apple_genre).argmax())]
