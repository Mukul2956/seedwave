"""Songs outside the catalog, looked up live on Apple's iTunes Search API."""
import httpx

API = "https://itunes.apple.com"
client = httpx.Client(timeout=10, headers={"User-Agent": "Seedwave/1.0"})


class AppleBusy(Exception):
    """Apple rate-limited us, or could not be reached."""


def _get(path: str, **params) -> list[dict]:
    try:
        r = client.get(f"{API}/{path}", params=params)
        r.raise_for_status()
        return r.json().get("results", [])
    except (httpx.HTTPError, ValueError) as e:
        raise AppleBusy(str(e)) from e


def to_song(x: dict) -> dict:
    return dict(
        id=x["trackId"], title=x["trackName"], artist=x["artistName"], lead=x["artistName"],
        album=x.get("collectionName", ""), cover=x.get("artworkUrl100", ""), preview=x["previewUrl"],
        link=x.get("trackViewUrl", ""), genre=None, year=int(x.get("releaseDate", "0")[:4] or 0),
        color="#c9c4b8", peaks=None, x=None, y=None,
        language="", apple_genre=x.get("primaryGenreName", ""),
    )


def _songs(results: list[dict]) -> list[dict]:
    return [to_song(x) for x in results if x.get("previewUrl") and x.get("kind") == "song"]


def search(q: str, n: int) -> list[dict]:
    return _songs(_get("search", term=q, entity="song", limit=n, country="IN"))


def lookup(song_id: int) -> dict | None:
    songs = _songs(_get("lookup", id=song_id, country="IN"))
    return songs[0] if songs else None


def audio(url: str) -> bytes:
    try:
        r = client.get(url)
        r.raise_for_status()
        return r.content
    except httpx.HTTPError as e:
        raise AppleBusy(str(e)) from e
