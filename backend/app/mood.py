"""What a song feels like, from Essentia's open models (CC BY-NC-SA 4.0).

Discogs-EffNet listens to the song; two small heads on top of it name the mood ("love",
"epic", "party"...) and say whether anyone is singing.
"""
from functools import cached_property
from pathlib import Path

import numpy as np

from app.model_files import model_file

SR = 16_000
MEL_BANK = np.load(Path(__file__).with_name("mood_mel_bank.npy"))  # 257 frequencies x 96 mel bands
HANN = np.hanning(513)[:-1].astype(np.float32)


def patches(wave: np.ndarray) -> np.ndarray:
    """Two-second log-mel patches, as Essentia's TensorflowInputMusiCNN makes them."""
    if len(wave) < 2.2 * SR:
        wave = np.tile(wave, -(-int(2.2 * SR) // max(1, len(wave))))
    frames = np.lib.stride_tricks.sliding_window_view(wave, 512)[::256] * HANN
    mel = np.log10(1 + 10_000 * ((np.abs(np.fft.rfft(frames, axis=1)) ** 2) @ MEL_BANK)).astype(np.float32)
    return np.stack([mel[i : i + 128] for i in range(0, len(mel) - 127, 128)])


class Mood:
    @staticmethod
    def _session(name: str):
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.enable_cpu_mem_arena = False
        options.intra_op_num_threads = 1  # as in app/clap.py
        return ort.InferenceSession(str(model_file(f"mood/{name}.onnx")), options, providers=["CPUExecutionProvider"])

    @cached_property
    def body(self):
        return self._session("effnet")

    @cached_property
    def moods(self):
        return self._session("moodtheme")

    @cached_property
    def voice(self):
        return self._session("voice")

    def listen(self, wave: np.ndarray) -> dict[str, np.ndarray]:
        """Averages over the song: the 1280-dim embedding, 56 mood scores, and how sung it is."""
        _, emb = self.body.run(None, {"melspectrogram": patches(wave)})
        head = lambda s: s.run(None, {"embeddings": emb})[0].mean(0)
        return dict(effnet=emb.mean(0), mood=head(self.moods), voice=head(self.voice)[1:])
