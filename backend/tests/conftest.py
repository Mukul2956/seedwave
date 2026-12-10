import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import itunes, main
from app.language import Guesser
from app.ranking import unit
from app.sound import BUCKETS, Ear
from app.store import MemoryStore

DIM = 16


def make_song(i: int) -> dict:
    return dict(id=1000 + i, title=f"Song {i}", artist=f"Artist {i // 5}", lead=f"Artist {i // 5}", album="", cover="c",
                preview=f"https://p/{i}", link="l", genre="jazz" if i >= 60 else "phonk",
                language="hi" if 20 <= i < 45 else "mr" if i >= 78 else "en", apple_genre="Bollywood" if 20 <= i < 45 else "Pop", year=2020, color="#fff", peaks=[1], x=i / 100, y=0.0)


OUTSIDE = {"trackId": 77, "trackName": "Elsewhere", "artistName": "Somebody", "previewUrl": "https://p/77",
           "kind": "song", "releaseDate": "2021-01-01", "primaryGenreName": "Bollywood"}


class FakeClap:
    name = "fake"

    def embed_text(self, text):
        return unit(np.ones(DIM, dtype=np.float32))

    def embed_audio(self, wave):
        return unit(np.ones(DIM, dtype=np.float32))


class FakeMood:
    def listen(self, wave):
        return {"effnet": np.ones(DIM, dtype=np.float32)}


@pytest.fixture
def apple(monkeypatch):
    """A stand-in for Apple's API. Set `down` to make it fail."""

    class Apple:
        down = False

        def get(self, path, **params):
            if self.down:
                raise itunes.AppleBusy("403")
            return [OUTSIDE] if path == "search" or params.get("id") == 77 else []

    fake = Apple()
    monkeypatch.setattr(itunes, "_get", fake.get)
    monkeypatch.setattr(itunes, "audio", lambda url: b"")
    monkeypatch.setattr("app.audio.decode", lambda data, rate=48_000: np.ones(48_000 * 12, dtype=np.float32))
    return fake


@pytest.fixture
def client(apple):
    rng = np.random.default_rng(0)
    songs = [make_song(i) for i in range(80)]
    vecs = {"clap": DIM, "sound": DIM + 4}
    vecs = {k: unit(rng.normal(size=(80, n)).astype(np.float32)) for k, n in vecs.items()}
    s = main.state
    s.store, s.clap = MemoryStore(songs, vecs), FakeClap()
    s.mood = FakeMood()
    s.projection = dict(clap_mean=np.zeros(DIM), effnet_mean=np.zeros(DIM), matrix=np.eye(2 * DIM, DIM), mood_weights=np.zeros((2 * DIM, 4)),
                        mood_bias=np.zeros(4), text_mean=np.zeros(DIM))
    s.projection |= dict(idf=np.ones(BUCKETS), word_weights=np.zeros((BUCKETS, 4)), word_bias=np.zeros(4))
    s.ear = Ear(s.projection, dict(names=np.array(["artist 5"]), counts=np.array([5]), vectors=np.ones((1, DIM))))
    s.guesser = Guesser(songs, dict(codes=np.array(["en", "hi"]), weights=np.zeros((2 * DIM, 2)), bias=np.zeros(2)))
    s.aliases = {"jazz": "jazz"}
    main.recent.clear()
    return TestClient(main.app, base_url="http://testserver/api")  # no `with`: the real model must not load
