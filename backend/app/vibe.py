"""Reads genre names out of a vibe search.

CLAP's text side has never heard of phonk or Odia music, but the catalog has. So when
someone names a genre, the search stays inside it and CLAP ranks by the rest of the words.
"""
import re


def find_genres(text: str, aliases: dict[str, str]) -> list[str]:
    """Genres named in the text. Longer names win, so "desi hip hop" is not also "hip hop"."""
    text = " " + re.sub(r"[^\w&]+", " ", text.lower()).strip() + " "
    found = []
    for alias in sorted(aliases, key=len, reverse=True):
        if f" {alias} " in text:
            found.append(aliases[alias])
            text = text.replace(f" {alias} ", "  ")
    return list(dict.fromkeys(found))
