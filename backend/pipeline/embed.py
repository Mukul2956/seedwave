"""Phase 2 - listen to every preview in data/catalog.jsonl and embed it with CLAP.

Resumable, and --follow keeps going while harvest is still adding songs.

    python -m pipeline.embed --follow
    python -m pipeline.embed --sample 30     # 30 songs a genre, every checkpoint, for eval
"""
import argparse
import itertools
import json
import time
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


class Store:
    """Append-only shards, one .npz per flush."""

    def __init__(self, folder, models):
        self.folder, self.models = folder, models
        folder.mkdir(parents=True, exist_ok=True)
        self.done: set[int] = set()
        for f in folder.glob("shard_*.npz"):
            self.done |= set(np.load(f)["ids"].tolist())
        self.pending, self.vecs = [], {k: [] for k in models}

    def add(self, infos, vecs):
        self.pending += infos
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
        self.pending, self.vecs = [], {k: [] for k in self.models}


def sample(rows: list[dict], per_genre: int) -> list[dict]:
    """The same balanced sample every time, spread over each genre's artists."""
    rng = np.random.default_rng(42)
    out = []
    for g in GENRES:
        mine = [r for r in rows if r["genre"] == g]
        out += [mine[i] for i in rng.permutation(len(mine))[:per_genre]]
    return out


def harvest_finished() -> bool:
    done = json.loads(STATE.read_text("utf8")) if STATE.exists() else {}
    return len(done) >= sum(len(artists(g)) for g in GENRES) - 5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--follow", action="store_true")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    from pipeline.clap import Clap  # here, so worker processes do not load torch

    keys = list(MODELS) if args.sample else [MODEL]
    models = {k: Clap(MODELS[k]) for k in keys}
    store, failed, n, t0 = Store(DATA / "sample" if args.sample else RAW, keys), set(), 0, time.time()
    print(f"models ready on {next(iter(models.values())).device}, {len(store.done)} already embedded", flush=True)

    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            finished = not args.follow or harvest_finished()
            rows = sample(load_catalog(), args.sample) if args.sample else load_catalog()
            todo = [r for r in rows if r["id"] not in store.done and r["id"] not in failed]
            if not todo:
                if finished:
                    break
                time.sleep(20)
                continue
            # Download up to 96 ahead while the GPU works through them 16 at a time.
            stream = (x for i in range(0, len(todo), 96) for x in pool.map(load_one, todo[i : i + 96]))
            while group := list(itertools.islice(stream, 16)):
                ok = []
                for row, wave, info, err in group:
                    if err:
                        failed.add(row["id"])
                        print("skip", row["artist"], "-", row["title"], err, flush=True)
                    else:
                        ok.append((wave, info))
                if not ok:
                    continue
                waves = [w for w, _ in ok]
                store.add([x for _, x in ok], {k: m.embed_audio(waves) for k, m in models.items()})
                store.done |= {x["id"] for _, x in ok}
                n += len(ok)
                if n % 160 < 16:
                    print(f"{n} embedded, {n / (time.time() - t0):.1f}/s, {len(failed)} failed", flush=True)
    store.flush()
    print(f"done: {n} new, {len(store.done)} total, {len(failed)} failed")


if __name__ == "__main__":
    main()
