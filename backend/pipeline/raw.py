"""Loads what embed.py wrote, aligned with the catalog."""
import json
from pathlib import Path

import numpy as np

from pipeline.harvest import DATA, load_catalog

RAW = DATA / "raw"


def load_raw(keys: tuple[str, ...], folder: Path = RAW) -> tuple[list[dict], dict[str, np.ndarray]]:
    feats = {}
    for line in (folder / "features.jsonl").read_text("utf8").splitlines():
        f = json.loads(line)
        feats[f["id"]] = f
    ids, vecs = [], {k: [] for k in keys}
    for shard in sorted(folder.glob("shard_*.npz")):
        with np.load(shard) as z:
            ids.append(z["ids"])
            for k in keys:
                vecs[k].append(z[k])
    ids = np.concatenate(ids)
    where = {int(i): n for n, i in enumerate(ids)}
    rows = [{**r, **feats[r["id"]]} for r in load_catalog() if r["id"] in where and r["id"] in feats]
    order = [where[r["id"]] for r in rows]
    return rows, {k: np.concatenate(v)[order] for k, v in vecs.items()}
