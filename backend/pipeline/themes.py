"""Searches for albums whose name says what mood their songs are in.

Compilations are the only place Apple tells us this: no song is tagged "love song", but
somebody chose every song on "Ultimate Bollywood Love Songs".
"""
import re
from collections import Counter, defaultdict

THEMES = {  # checked in this order
    "devotional": r"bhajan|bhakti|devotional|aarti|mantra|chalisa|krishna|\bram\b|shiv|ganesh|spiritual|worship|gospel|hymn|amritvani|stotra|gurbani|shabad",
    "sad": r"\bsad\b|heart ?break|broken heart|\bdard|judaai|bewafa|alvida|\btears?\b|lonely|missing you|breakup|break up|\bcry",
    "love": r"\blove\b|romantic|romance|romantica|valentine|\bishq|\bpyaar|mohabbat|kaadhal|kadhal|\bprema?\b",
    "party": r"party|dance|\bdj\b|club|bhangra|workout|\bgym\b|banger",
}
NOT = re.compile(r"karaoke|instrumental|tribute|cover|lo-?fi|slowed|remix|jukebox|mashup|non ?stop|jhankar|soundtrack|motion picture|episode|podcast|8d|meditation music|kids|nursery", re.I)

WORDS = {
    "love": ["love songs", "romantic songs", "romantic hits", "valentine"],
    "sad": ["sad songs", "heartbreak", "broken heart"],
    "party": ["party hits", "dance hits", "party songs"],
    "devotional": ["bhajan", "devotional songs"],
}
LANGUAGES = ["hindi", "bollywood", "punjabi", "tamil", "telugu", "odia"]

SEARCHES = [("hindi" if lang == "bollywood" else lang, f"{lang} {w}") for lang in LANGUAGES for words in WORDS.values() for w in words]
SEARCHES += [("hindi", q) for q in (
    "arijit singh love", "arijit singh sad", "atif aslam romantic", "shreya ghoshal romantic", "90s romantic hits hindi",
    "kumar sanu romantic", "udit narayan love songs", "kishore kumar romantic", "kishore kumar sad songs", "lata mangeshkar love songs",
    "mohammed rafi romantic", "mukesh sad songs", "dard bhare geet", "bewafa songs", "ishq", "mohabbat songs", "pyaar songs",
    "bollywood wedding songs", "shaadi songs", "bollywood dance party", "krishna bhajan", "ram bhajan", "shiv bhajan", "ganesh aarti",
    "hanuman chalisa", "mata bhajan", "sai bhajan", "romantic duets hindi", "soft romantic bollywood", "mithoon love", "pritam love songs",
    "old hindi romantic songs", "evergreen romantic hits", "new romantic hits bollywood", "breakup songs hindi", "love ballads bollywood")]
SEARCHES += [("english", q) for q in (
    "love songs", "greatest love songs", "romantic ballads", "power ballads love", "soul love songs", "sad songs", "heartbreak songs",
    "breakup songs", "party hits", "dance party anthems", "club hits", "worship songs", "gospel hits")]


def theme_of(album: dict, query: str) -> str | None:
    name = album.get("collectionName", "")
    if NOT.search(name) or album.get("trackCount", 0) < 5:
        return None
    return next((t for t, words in THEMES.items() if re.search(words, name, re.I)), None)


def genre_for(language: str, theme: str, apple_genre: str) -> str:
    """The catalog genre for a song that came from an album rather than an artist."""
    if theme == "devotional":
        return "devotional"
    if "Ghazal" in apple_genre or "Sufi" in apple_genre:
        return "sufi"
    # A search for Tamil songs also finds Bollywood ones, so Apple's own label comes first.
    if apple_genre in APPLE:
        return APPLE[apple_genre]
    return {"hindi": "bollywood", "english": "pop"}.get(language, language)


APPLE = {"Bollywood": "bollywood", "Tamil": "tamil", "Telugu": "telugu", "Odia": "odia", "Punjabi": "punjabi",
         "Punjabi Pop": "punjabi", "R&B/Soul": "soul", "Soul": "soul", "Dance": "edm", "Rock": "rock",
         "Country": "country", "Hip-Hop/Rap": "hiphop", "House": "house"}


PLAYED = re.compile(r"saxophone|amapiano|flute|piano|violin|guitar|sitar|santoor|veena", re.I)  # not sung


def song_themes(lines: list[dict]) -> dict[int, str]:
    """The mood of each song that most of its albums agree on."""
    votes: dict[int, Counter] = defaultdict(Counter)
    for x in lines:
        if not PLAYED.search(x["album"]):
            votes[x["id"]][x["theme"]] += 1
    return {i: v.most_common(1)[0][0] for i, v in votes.items() if v.most_common(1)[0][1] > 0.6 * v.total()}
