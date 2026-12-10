"""CLAP at run time: audio and text in, 512-dim unit vectors out.

This is the model the catalog was embedded with, compressed to 8 bits and run by ONNX
Runtime, which is small enough for free hosting. The pipeline uses the full one, in
pipeline/clap.py. Each half loads on first use: most requests need neither.
"""
from functools import cached_property
from pathlib import Path

import numpy as np

from app.audio import windows
from app.model_files import model_file
from app.ranking import unit

MEL_BANK = np.load(Path(__file__).with_name("mel_bank.npy"))  # 513 frequencies x 64 mel bands


def mel(batch: np.ndarray) -> np.ndarray:
    """Log-mel spectrogram, the same as transformers' ClapFeatureExtractor makes."""
    padded = np.pad(batch, ((0, 0), (512, 512)), mode="reflect")
    frames = np.lib.stride_tricks.sliding_window_view(padded, 1024, axis=1)[:, ::480]
    hann = np.hanning(1025)[:-1].astype(np.float32)
    out = []
    for clip in frames:  # one clip at a time: the spectra are large
        power = np.abs(np.fft.rfft(clip * hann, axis=1)) ** 2
        out.append(10 * np.log10(np.maximum(power @ MEL_BANK, 1e-10)))
    return np.stack(out)[:, None].astype(np.float32)  # (batch, 1, frames, 64)


class Clap:
    name = "laion/larger_clap_music_and_speech"

    @staticmethod
    def _session(half: str):
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.enable_cpu_mem_arena = False  # trades a little speed for a lot of memory
        options.intra_op_num_threads = 1  # the host has one CPU; more threads made it 11 times slower
        return ort.InferenceSession(str(model_file(f"onnx/{half}_model_quantized.onnx")), options,
                                    providers=["CPUExecutionProvider"])

    @cached_property
    def audio(self):
        return self._session("audio")

    @cached_property
    def text(self):
        return self._session("text")

    @cached_property
    def tokenizer(self):
        from tokenizers import Tokenizer

        tok = Tokenizer.from_file(str(model_file("tokenizer.json")))
        tok.enable_truncation(77)
        return tok

    def embed_audio(self, wave: np.ndarray) -> np.ndarray:
        """The mean over three 10 s windows."""
        (out,) = self.audio.run(None, {"input_features": mel(windows(wave))})
        return unit(unit(out).mean(0)).astype(np.float32)

    def embed_text(self, text: str) -> np.ndarray:
        (out,) = self.text.run(None, {"input_ids": np.array([self.tokenizer.encode(text).ids], dtype=np.int64)})
        return unit(out[0]).astype(np.float32)
