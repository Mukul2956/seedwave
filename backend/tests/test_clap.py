"""Slow: loads the real model. Run with: pytest -m slow"""
import numpy as np
import pytest

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def clap():
    from app.clap import Clap

    return Clap()


def test_spectrogram_matches_the_official_one(clap):
    wave = np.random.default_rng(0).normal(scale=0.1, size=480_000).astype(np.float32)
    ref = clap.extractor(wave, sampling_rate=48_000, return_tensors="pt")["input_features"]
    assert (ref - clap.mel(wave[None]).cpu()).abs().max() < 0.05


def test_different_prompts_get_different_vectors(clap):
    """laion/larger_clap_music fails this: its text tower returns one vector for everything."""
    v = clap.embed_text(["heavy metal guitar", "calm solo piano"])
    assert v[0] @ v[1] < 0.9
