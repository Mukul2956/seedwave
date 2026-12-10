"""Phase 2 - listen to every preview in data/catalog.jsonl: CLAP for the sound, Whisper for the
language, Essentia for the mood.

Resumable.

    python -m pipeline.embed
    python -m pipeline.embed --sample 30     # 30 songs a genre, every checkpoint, for eval
"""
import argparse
import itertools
import json
import time
from collections import deque
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from pipeline.harvest import DATA, STATE, load_catalog
from pipeline.genres import GENRES, artists
from pipeline.listen import load_one

MODELS = {
    "music": "laion/larger_clap_music",
    "music_speech": "laion/larger_clap_music_and_speech",
    "htsat": "laion/clap-htsat-unfused",
}
MODEL = "music_speech"  # what the app uses, see eval/compare_models.py
RAW = DATA / "raw"
MOOD = ("effnet", "mood", "voice")


class Store:
    """Append-only shards, one .npz per flush. `keys` says what a song needs to count as done."""

    def __init__(self, folder, keys):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        done: dict[str, set[int]] = {k: set() for k in keys}
        for f in folder.glob("shard_*.npz"):
            with np.load(f) as z:
                for k in set(z.files) & set(keys):
                    done[k] |= set(z["ids"].tolist())
        self.done = set.intersection(*done.values())
        self.pending, self.vecs = [], {k: [] for k in keys}

    def add(self, infos, vecs):
        self.pending += infos
        self.done |= {x["id"] for x in infos}
        for k, v in vecs.items():
            self.vecs[k].append(v)
        if len(self.pending) >= 192:
            self.flush()

    def flush(self):
        if not self.pending:
            return
        ids = np.array([p["id"] for p in self.pending], dtype=np.int64)
        np.savez(self.folder / f"shard_{time.time_ns()}.npz", ids=ids, **{k: np.concatenate(v) for k, v in self.vecs.items()})
        with (self.folder / "features.jsonl").open("a", encoding="utf8") as f:
            f.writelines(json.dumps(p) + "\n" for p in self.pending)
        self.pending, self.vecs = [], {k: [] for k in self.vecs}


def sample(rows: list[dict], per_genre: int) -> list[dict]:
    """The same balanced sample every time, spread over each genre's artists."""
    rng = np.random.default_rng(42)
    out = []
    for g in GENRES:
        mine = [r for r in rows if r["genre"] == g]
        out += [mine[i] for i in rng.permutation(len(mine))[:per_genre]]
    return out


def ahead(pool, rows, n=64):
    """load_one for every row, keeping n downloads on the go."""
    rows, waiting = iter(rows), deque()
    while True:
        waiting.extend(pool.submit(load_one, r) for r in itertools.islice(rows, n - len(waiting)))
        if not waiting:
            return
        yield waiting.popleft().result()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--workers", type=int, default=9)
    args = ap.parse_args()

    from pipeline.clap import Clap  # here, so worker processes do not load torch
    from pipeline.language import Language

    keys = list(MODELS) if args.sample else [MODEL]
    models = {k: Clap(MODELS[k]) for k in keys}
    language = None if args.sample else Language()
    store = Store(DATA / "sample" if args.sample else RAW, keys if args.sample else [MODEL, "language", *MOOD])
    rows = sample(load_catalog(), args.sample) if args.sample else load_catalog()
    todo, failed, n, t0 = [r for r in rows if r["id"] not in store.done], 0, 0, time.time()
    np.random.default_rng(0).shuffle(todo)  # so a half-finished run is already a fair sample
    print(f"{len(store.done)} done, {len(todo)} to go", flush=True)

    with ProcessPoolExecutor(args.workers) as pool:
        stream = ahead(pool, todo)
        while group := list(itertools.islice(stream, 16)):
            for row, *_, err in group:
                if err:
                    failed += 1
                    print("skip", row["artist"], "-", row["title"], err, flush=True)
            ok = [x for x in group if not x[-1]]
            if not ok:
                continue
            _, waves, low, infos, moods, _ = zip(*ok)
            vecs = {k: m.embed_audio(list(waves)) for k, m in models.items()}
            if language:
                vecs["language"] = language.listen(list(low))
                vecs |= {k: np.stack([m[k] for m in moods]).astype(np.float16) for k in MOOD}
            store.add(list(infos), vecs)
            n += len(ok)
            if n % 320 < 16:
                print(f"{n} heard, {n / (time.time() - t0):.1f}/s, {failed} failed", flush=True)
    store.flush()
    print(f"done: {n} new, {len(store.done)} total, {failed} failed")


if __name__ == "__main__":
    main()
