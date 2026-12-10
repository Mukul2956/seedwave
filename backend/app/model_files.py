"""Fetches the models the API runs, as ONNX files.

    python -m app.model_files

vercel.json runs this while building, so the text half (127 MB) ships with the app. The audio
half (78 MB) and the mood models (21 MB) would not fit under Vercel's 500 MB limit, and only
songs outside the catalog need them, so they are downloaded on first use.
"""
import os
import shutil
import tempfile
import urllib.request
from pathlib import Path

REPO = "https://huggingface.co/Xenova/larger_clap_music_and_speech/resolve/e9fd5ac1dbf3280936a7fc3ec8a020453ff184db/"
ESSENTIA = "https://essentia.upf.edu/models/"
ELSEWHERE = {
    "mood/effnet.onnx": ESSENTIA + "feature-extractors/discogs-effnet/discogs-effnet-bsdynamic-1.onnx",
    "mood/moodtheme.onnx": ESSENTIA + "classification-heads/mtg_jamendo_moodtheme/mtg_jamendo_moodtheme-discogs-effnet-1.onnx",
    "mood/voice.onnx": ESSENTIA + "classification-heads/voice_instrumental/voice_instrumental-discogs-effnet-1.onnx",
}
SHIPPED = Path(__file__).resolve().parents[1] / "model"


def model_file(name: str) -> Path:
    if (SHIPPED / name).exists():
        return SHIPPED / name
    folder = SHIPPED if os.access(SHIPPED.parent, os.W_OK) else Path(tempfile.gettempdir()) / "seedwave-model"
    path = folder / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + f".{os.getpid()}.part")
        with urllib.request.urlopen(ELSEWHERE.get(name, REPO + name), timeout=120) as r, part.open("wb") as f:
            shutil.copyfileobj(r, f)
        part.replace(path)
    return path


if __name__ == "__main__":
    for name in ("onnx/text_model_quantized.onnx", "tokenizer.json"):
        print(model_file(name))
