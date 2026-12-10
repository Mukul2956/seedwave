"""Phase 1 - build data/catalog.jsonl from Apple's iTunes Search API.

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

DATA = Path(__file__).resolve().parents[2] / "data"
CATALOG, STATE = DATA / "catalog.jsonl", DATA / "harvest_state.json"
PER_ARTIST = 14
PACE = 3.1  # seconds between requests

JUNK = re.compile(
    r"karaoke|tribute|made famous|originally performed|8d audio|instrumental version|workout mix|"
    r"ringtone|interview|commentary|lullaby rendition|nightcore|\bskit\b|voice memo",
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


def fetch(artist: str) -> list[dict]:
    for attempt in range(6):
        try:
            r = requests.get(
                "https://itunes.apple.com/search",
                params=dict(term=artist, entity="song", attribute="artistTerm", limit=80, country="IN"),
                timeout=25,
            )
            if r.status_code == 200:
                return r.json()["results"]
        except (requests.RequestException, ValueError):
            pass
        time.sleep(15 * (attempt + 1))  # Apple answers 403 when paced too fast
    raise RuntimeError(f"gave up on {artist}")


def pick(artist: str, genre: str, results: list[dict], seen: set) -> list[dict]:
    want, rows = norm(artist), []
    for x in results:
        if not x.get("previewUrl") or x.get("kind") != "song":
            continue
        if want not in {norm(p) for p in split_artists(x["artistName"])}:
            continue
        if JUNK.search(x["trackName"] + " " + x.get("collectionName", "")):
            continue
        if x.get("trackTimeMillis", 0) < 45_000:
            continue
        key = (want, base_title(x["trackName"]))
        if key in seen or x["trackId"] in seen:
            continue
        seen.update((key, x["trackId"]))
        rows.append(dict(
            id=x["trackId"], title=x["trackName"], artist=x["artistName"], lead=artist,
            album=x.get("collectionName", ""), cover=x["artworkUrl100"], preview=x["previewUrl"],
            link=x.get("trackViewUrl", ""), genre=genre, apple_genre=x.get("primaryGenreName", ""),
            year=int(x.get("releaseDate", "0")[:4] or 0),
        ))
        if len(rows) == PER_ARTIST:
            break
    return rows


def load_catalog() -> list[dict]:
    if not CATALOG.exists():
        return []
    return [json.loads(l) for l in CATALOG.read_text("utf8").splitlines() if l.strip()]


def main() -> None:
    DATA.mkdir(exist_ok=True)
    done = json.loads(STATE.read_text("utf8")) if STATE.exists() else {}
    seen: set = set()
    for row in load_catalog():
        seen.update((row["id"], (norm(row["lead"]), base_title(row["title"]))))
    jobs = [(g, a) for g in GENRES for a in artists(g) if f"{g}/{a}" not in done]
    with CATALOG.open("a", encoding="utf8") as f:
        for genre, artist in tqdm(jobs, mininterval=20):
            t = time.time()
            try:
                rows = pick(artist, genre, fetch(artist), seen)
            except RuntimeError as e:
                tqdm.write(str(e))
                continue
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            done[f"{genre}/{artist}"] = len(rows)
            STATE.write_text(json.dumps(done, ensure_ascii=False, indent=0), "utf8")
            time.sleep(max(0, PACE - (time.time() - t)))

    counts = Counter(r["genre"] for r in load_catalog())
    print("\n".join(f"{n:5d}  {g}" for g, n in counts.most_common()))
    print("total", sum(counts.values()))
    print("artists with < 3 tracks:", [k for k, v in done.items() if v < 3])


if __name__ == "__main__":
    main()
