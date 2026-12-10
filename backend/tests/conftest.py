import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import itunes, main
from app.ranking import unit
from app.store import MemoryStore

DIM = 16


def make_song(i: int) -> dict:
    return dict(id=1000 + i, title=f"Song {i}", artist=f"Artist {i // 5}", lead=f"Artist {i // 5}", album="", cover="c",
                preview=f"https://p/{i}", link="l", genre="jazz" if i >= 60 else "phonk", year=2020, color="#fff", peaks=[1], x=i / 100, y=0.0)


OUTSIDE = {"trackId": 77, "trackName": "Elsewhere", "artistName": "Somebody", "previewUrl": "https://p/77",
           "kind": "song", "releaseDate": "2021-01-01"}


class FakeClap:
    name = "fake"

    def embed_text(self, text):
        return unit(np.ones(DIM, dtype=np.float32))

    def embed_audio(self, wave):
        return unit(np.ones(DIM, dtype=np.float32))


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
    monkeypatch.setattr("app.audio.decode", lambda data: np.ones(48_000 * 12, dtype=np.float32))
    return fake


@pytest.fixture
def client(apple):
    rng = np.random.default_rng(0)
    songs = [make_song(i) for i in range(80)]
    vecs = unit(rng.normal(size=(80, DIM)).astype(np.float32))
    s = main.state
    s.store, s.clap = MemoryStore(songs, {"clap": vecs, "sound": vecs}), FakeClap()
    s.projection = dict(mean=np.zeros(DIM), matrix=np.eye(DIM), text_mean=np.zeros(DIM))
    s.aliases = {"jazz": "jazz"}
    s.map_json = b'{"id":[]}'
    main.recent.clear()
    return TestClient(main.app, base_url="http://testserver/api")  # no `with`: the real model must not load
