"""CLAP wrapper: audio and text in, 512-dim unit vectors out.

The mel spectrogram runs in torch rather than through ClapFeatureExtractor, which is
numpy-only and slower than the model itself. tests/test_clap.py checks the two agree.
"""
from functools import cached_property

import numpy as np
import torch
from transformers import AutoTokenizer, ClapFeatureExtractor, ClapModel

from app.audio import SR

WINDOW = 10 * SR
DEFAULT_MODEL = "laion/larger_clap_music_and_speech"  # larger_clap_music has a collapsed text tower


def windows(wave: np.ndarray, n: int = 3) -> np.ndarray:
    """n evenly spaced 10 s windows. Short clips are repeated to fill one, as CLAP expects."""
    if len(wave) < WINDOW:
        wave = np.tile(wave, -(-WINDOW // max(1, len(wave))))
    starts = np.linspace(0, len(wave) - WINDOW, n).astype(int)
    return np.stack([wave[s : s + WINDOW] for s in starts])


def _tensor(out) -> torch.Tensor:
    # transformers 4 returns the projected tensor, 5 wraps it
    return out if isinstance(out, torch.Tensor) else out.pooler_output


class Clap:
    def __init__(self, name: str = DEFAULT_MODEL, device: str | None = None):
        self.name = name
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = ClapModel.from_pretrained(name).to(self.device).eval()
        self.extractor = ClapFeatureExtractor.from_pretrained(name)
        self.mel_bank = torch.tensor(self.extractor.mel_filters_slaney, dtype=torch.float32, device=self.device)
        self.hann = torch.hann_window(1024, device=self.device)

    @cached_property
    def tokenizer(self):
        return AutoTokenizer.from_pretrained(self.name)

    def mel(self, batch: np.ndarray) -> torch.Tensor:
        x = torch.from_numpy(batch).to(self.device)
        spec = torch.stft(x, 1024, 480, window=self.hann, return_complex=True, pad_mode="reflect").abs() ** 2
        mel = (spec.transpose(1, 2) @ self.mel_bank).clamp(min=1e-10)
        return (10 * mel.log10()).unsqueeze(1)  # (B, 1, frames, 64)

    @torch.inference_mode()
    def embed_audio(self, waves: list[np.ndarray], batch: int = 24) -> np.ndarray:
        """One unit vector per waveform: the mean over its 10 s windows."""
        wins = [windows(w) for w in waves]
        flat = np.concatenate(wins)
        out = []
        for i in range(0, len(flat), batch):
            feats = self.mel(flat[i : i + batch])
            is_longer = torch.zeros(len(feats), 1, dtype=torch.bool, device=self.device)
            with torch.autocast(self.device, torch.float16, enabled=self.device == "cuda"):
                e = _tensor(self.model.get_audio_features(input_features=feats, is_longer=is_longer)).float()
            out.append(torch.nn.functional.normalize(e, dim=-1).float().cpu().numpy())
        out, means, at = np.concatenate(out), [], 0
        for w in wins:
            m = out[at : at + len(w)].mean(0)
            means.append(m / np.linalg.norm(m))
            at += len(w)
        return np.stack(means).astype(np.float32)

    @torch.inference_mode()
    def embed_text(self, texts: list[str]) -> np.ndarray:
        tok = self.tokenizer(texts, return_tensors="pt", padding=True, truncation=True, max_length=77).to(self.device)
        e = _tensor(self.model.get_text_features(**tok))
        return torch.nn.functional.normalize(e, dim=-1).float().cpu().numpy()
