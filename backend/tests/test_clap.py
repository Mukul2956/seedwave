"""Slow: loads the real models. Run with: pytest -m slow"""
import numpy as np
import pytest

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def full():
    from pipeline.clap import Clap

    return Clap()


@pytest.fixture(scope="module")
def small():
    from app.clap import Clap

    return Clap()


@pytest.fixture(scope="module")
def wave():
    t = np.arange(48_000 * 30) / 48_000
    noise = np.random.default_rng(0).normal(scale=0.02, size=len(t))
    return (0.3 * np.sin(2 * np.pi * 220 * t) * (1 + np.sin(2 * np.pi * 2 * t)) + noise).astype(np.float32)


def test_both_spectrograms_match_the_official_one(full, wave):
    from app.clap import mel

    clip = wave[:480_000]
    ref = full.extractor(clip, sampling_rate=48_000, return_tensors="pt")["input_features"].numpy()
    assert np.abs(ref - full.mel(clip[None]).cpu().numpy()).max() < 0.05
    assert np.abs(ref - mel(clip[None])).max() < 0.05


def test_the_small_model_hears_what_the_full_one_hears(full, small, wave):
    assert full.embed_audio([wave])[0] @ small.embed_audio(wave) > 0.98


def test_the_small_model_reads_what_the_full_one_reads(full, small):
    text = "sad piano on a rainy night"
    assert full.embed_text([text])[0] @ small.embed_text(text) > 0.95


def test_different_prompts_get_different_vectors(small):
    """laion/larger_clap_music fails this: its text half returns one vector for everything."""
    assert small.embed_text("heavy metal guitar") @ small.embed_text("calm solo piano") < 0.9
