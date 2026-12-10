"""Phase 1 - build data/catalog.jsonl from Apple's iTunes Search API.

Two sources: the artists in genres.py, then albums whose name gives away the mood of every
song on them ("Ultimate Bollywood Love Songs"). The second kind also goes into
data/themes.jsonl, which teaches the app what a love song sounds like.

One request per artist, paced under Apple's ~20 requests/minute. Resumable: finished
artists are recorded in data/harvest_state.json. Run from backend/:

    python -m pipeline.harvest
"""
import json
import re
import time
import unicodedata
from collections import Counter
from pathlib import Path

import requests
from tqdm import tqdm

from pipeline.genres import GENRES, artists
from pipeline.themes import SEARCHES, genre_for, theme_of

DATA = Path(__file__).resolve().parents[1] / "data"
CATALOG, STATE, THEMES = DATA / "catalog.jsonl", DATA / "harvest_state.json", DATA / "themes.jsonl"
PER_ARTIST = 14
# Playlists stay in the seed's language, so Indian languages need enough songs of their own.
DEEP = {"bollywood": 60, "devotional": 40, "sufi": 40, "indianindie": 40, "desihiphop": 40,
        "punjabi": 40, "tamil": 40, "telugu": 40, "odia": 40}
PACE = 3.1  # seconds between requests

JUNK = re.compile(
    r"karaoke|tribute|made famous|originally performed|8d audio|instrumental version|workout mix|"
    r"ringtone|jukebox|mashup|jhankar|interview|commentary|lullaby rendition|nightcore|\bskit\b|voice memo",
    re.I,
)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold())
    return re.sub(r"[\W_]+", "", "".join(c for c in s if not unicodedata.combining(c)))


def base_title(t: str) -> str:
    """'FATALITY (Slowed) [feat. X]' -> 'fatality', so alternate versions collapse."""
    t = re.sub(r"[\(\[].*?[\)\]]", "", t)
    t = re.sub(r"\s+-\s+(slowed|sped up|remaster|live|remix|single|from|super|ultra).*$", "", t, flags=re.I)
    return norm(t) or norm(t + "x")


def split_artists(name: str) -> list[str]:
    return [name] + re.split(r",|&|\bfeat\.?|\bft\.?|\bx\b|\bwith\b", name)


def apple(path: str, **params) -> list[dict]:
    """One paced request."""
    for attempt in range(6):
        started = time.time()
        try:
            r = requests.get(f"https://itunes.apple.com/{path}", params=dict(country="IN", **params), timeout=25)
            time.sleep(max(0, PACE - (time.time() - started)))
            if r.status_code == 200:
                return r.json()["results"]
        except (requests.RequestException, ValueError):
            pass
        time.sleep(15 * (attempt + 1))  # Apple answers 403 when paced too fast
    raise RuntimeError(f"gave up on {path} {params}")


def usable(x: dict) -> bool:
    return bool(
        x.get("previewUrl") and x.get("kind") == "song"
        and not JUNK.search(x["trackName"] + " " + x.get("collectionName", ""))
        and 45_000 <= x.get("trackTimeMillis", 0) <= 1_200_000
    )


def keys(title: str, *names: str) -> set[tuple[str, str]]:
    """One song often has several releases. Two with a title and an artist in common are the same."""
    return {(norm(p), base_title(title)) for n in names for p in split_artists(n) if norm(p)}


def to_row(x: dict, lead: str, genre: str) -> dict:
    return dict(
        id=x["trackId"], title=x["trackName"], artist=x["artistName"], lead=lead,
        album=x.get("collectionName", ""), cover=x["artworkUrl100"], preview=x["previewUrl"],
        link=x.get("trackViewUrl", ""), genre=genre, apple_genre=x.get("primaryGenreName", ""),
        year=int(x.get("releaseDate", "0")[:4] or 0),
    )


class Catalog:
    def __init__(self):
        self.seen: dict = {}  # track id or (artist, title) -> track id
        for r in load_catalog():
            self._remember(r)
        self.file = CATALOG.open("a", encoding="utf8")

    def _remember(self, r: dict):
        for k in {r["id"], *keys(r["title"], r["artist"], r["lead"])}:
            self.seen.setdefault(k, r["id"])

    def known(self, x: dict, lead: str) -> int | None:
        for k in (x["trackId"], *keys(x["trackName"], x["artistName"], lead)):
            if k in self.seen:
                return self.seen[k]
        return None

    def add(self, row: dict):
        self._remember(row)
        self.file.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.file.flush()


def harvest_artist(cat: Catalog, genre: str, artist: str) -> int:
    limit, added = DEEP.get(genre, PER_ARTIST), 0
    for x in apple("search", term=artist, entity="song", attribute="artistTerm", limit=200 if genre in DEEP else 80):
        if added == limit:
            break
        if usable(x) and norm(artist) in {norm(p) for p in split_artists(x["artistName"])} and not cat.known(x, artist):
            cat.add(to_row(x, artist, genre))
            added += 1
    return added


def harvest_album(cat: Catalog, album: dict, language: str, theme: str) -> int:
    n = 0
    with THEMES.open("a", encoding="utf8") as f:
        for x in apple("lookup", id=album["collectionId"], entity="song", limit=100):
            if x.get("wrapperType") != "track" or not usable(x):
                continue
            lead = split_artists(x["artistName"])[1].strip()
            song_id = cat.known(x, lead)
            if not song_id:
                song_id = x["trackId"]
                cat.add(to_row(x, lead, genre_for(language, theme, x.get("primaryGenreName", ""))))
            f.write(json.dumps(dict(id=song_id, theme=theme, language=language, album=album["collectionName"]), ensure_ascii=False) + "\n")
            n += 1
    return n


def load_catalog() -> list[dict]:
    if not CATALOG.exists():
        return []
    return [json.loads(l) for l in CATALOG.read_text("utf8").splitlines() if l.strip()]


def main() -> None:
    DATA.mkdir(exist_ok=True)
    done = json.loads(STATE.read_text("utf8")) if STATE.exists() else {}
    cat = Catalog()

    def finish(key, n):
        done[key] = n
        STATE.write_text(json.dumps(done, ensure_ascii=False, indent=0), "utf8")

    jobs = [(f"{g}/{a}" + (f" x{DEEP[g]}" if g in DEEP else ""), g, a) for g in GENRES for a in artists(g)]
    for key, genre, artist in tqdm([j for j in jobs if j[0] not in done], mininterval=20):
        try:
            finish(key, harvest_artist(cat, genre, artist))
        except RuntimeError as e:
            tqdm.write(str(e))

    for language, query in tqdm(SEARCHES, mininterval=20):
        if f"search/{query}" in done:
            continue
        try:
            for album in apple("search", term=query, entity="album", limit=100):
                key, theme = f"album/{album['collectionId']}", theme_of(album, query)
                if theme and key not in done:
                    finish(key, harvest_album(cat, album, language, theme))
            finish(f"search/{query}", 1)
        except RuntimeError as e:
            tqdm.write(str(e))

    counts = Counter(r["genre"] for r in load_catalog())
    print("\n".join(f"{n:5d}  {g}" for g, n in counts.most_common()))
    print("total", sum(counts.values()))


if __name__ == "__main__":
    main()
