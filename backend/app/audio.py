"""Decoding. Kept free of torch so worker processes start fast and stay small."""
import io

import av
import numpy as np

SR = 48_000
WINDOW = 10 * SR  # what CLAP listens to at once


def decode(data: bytes, rate: int = SR) -> np.ndarray:
    """Compressed audio bytes to mono float32."""
    resampler = av.AudioResampler(format="flt", layout="mono", rate=rate)
    chunks = []
    with av.open(io.BytesIO(data)) as container:
        for frame in container.decode(audio=0):
            chunks += [f.to_ndarray()[0] for f in resampler.resample(frame)]
        chunks += [f.to_ndarray()[0] for f in resampler.resample(None)]
    return np.concatenate(chunks).astype(np.float32)


def peaks(wave: np.ndarray, n: int = 48) -> list[int]:
    """Loudness outline of the clip, 0-100, drawn as the waveform on each card."""
    rms = np.array([np.sqrt(np.mean(c**2)) for c in np.array_split(wave, n)])
    return (100 * rms / max(rms.max(), 1e-6)).astype(int).tolist()


def windows(wave: np.ndarray, n: int = 3) -> np.ndarray:
    """n evenly spaced 10 s windows. Short clips are repeated to fill one, as CLAP expects."""
    if len(wave) < WINDOW:
        wave = np.tile(wave, -(-WINDOW // max(1, len(wave))))
    starts = np.linspace(0, len(wave) - WINDOW, n).astype(int)
    return np.stack([wave[s : s + WINDOW] for s in starts])
