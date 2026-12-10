"""Fetch and decode one clip. Runs in worker processes: decoding holds the GIL, so threads
spend their time waiting on each other."""
import io
import time
from functools import cache

import numpy as np
import requests
from PIL import Image

from app.audio import SR, decode, peaks
from app.mood import SR as MOOD_SR
from app.mood import Mood


@cache
def http() -> requests.Session:
    return requests.Session()


def get(url: str) -> bytes:
    for attempt in range(3):
        try:
            r = http().get(url, timeout=30)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def brightness(wave: np.ndarray) -> float:
    """Spectral centroid in Hz, a cheap dark-to-bright measure."""
    seg = wave[: len(wave) // 4096 * 4096].reshape(-1, 4096) * np.hanning(4096)
    mag = np.abs(np.fft.rfft(seg, axis=1)).mean(0)
    return float((mag * np.fft.rfftfreq(4096, 1 / SR)).sum() / max(mag.sum(), 1e-6))


def cover_color(url: str) -> str:
    """Most vivid common colour on the album cover."""
    img = Image.open(io.BytesIO(get(url))).convert("RGB").resize((40, 40)).quantize(8)
    pal, best = img.getpalette(), (-1.0, "#888888")
    for count, i in img.getcolors():
        r, g, b = pal[i * 3 : i * 3 + 3]
        hi, lo = max(r, g, b), min(r, g, b)
        score = (hi - lo) / 255 * (count / 1600) ** 0.4 * (0.3 + hi / 255)
        best = max(best, (score, f"#{r:02x}{g:02x}{b:02x}"))
    return best[1]


@cache
def mood() -> Mood:
    return Mood()


def load_one(row: dict):
    """(row, 48 kHz wave for CLAP, 16 kHz wave for Whisper, features, mood vectors, error)"""
    try:
        data = get(row["preview"])
        wave, low = decode(data), decode(data, MOOD_SR)
        if len(wave) < 5 * SR:
            raise ValueError("clip too short")
        try:
            color = cover_color(row["cover"])
        except Exception:
            color = "#888888"
        return row, wave, low, dict(
            id=row["id"], color=color, peaks=peaks(wave), bright=round(brightness(wave)),
            loud=round(float(np.sqrt(np.mean(wave**2))), 4),
        ), mood().listen(low), None
    except Exception as e:
        return row, None, None, None, None, f"{type(e).__name__}: {e}"
