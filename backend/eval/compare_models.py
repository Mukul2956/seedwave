"""Which CLAP checkpoint, and which projection on top of it, finds the best neighbours?

A fifth of the artists in every genre are held out. Projections are fitted on the rest
and scored on songs by artists they have never heard.

    python -m eval.compare_models
"""
import numpy as np
import torch

from app.ranking import unit
from eval.metrics import artist_recall, neighbours, precision
from pipeline.embed import MODEL, MODELS
from pipeline.harvest import DATA
from pipeline.raw import load_raw


def holdout(genre, artist, share=0.2, seed=42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    held = set()
    for g in np.unique(genre):
        names = np.unique(artist[genre == g])
        held |= set(rng.choice(names, max(1, round(len(names) * share)), replace=False))
    return np.isin(artist, list(held))


def lda(x, artist, dim, shrink) -> tuple[np.ndarray, np.ndarray]:
    """Directions that differ between artists but stay put within one artist's songs."""
    mean = x.mean(0)
    x = x - mean
    _, inv = np.unique(artist, return_inverse=True)
    centers = np.stack([x[inv == i].mean(0) for i in range(inv.max() + 1)])
    within = np.cov((x - centers[inv]).T)
    within = (1 - shrink) * within + shrink * np.trace(within) / len(within) * np.eye(len(within))
    val, vec = np.linalg.eigh(within)
    white = vec / np.sqrt(val)
    between = np.cov((centers @ white).T)
    val, vec = np.linalg.eigh(between)
    return mean, (white @ vec[:, ::-1][:, :dim]).astype(np.float32)


def contrastive(x, genre, artist, dim=256, steps=1500, artist_weight=0.5, keep=1.0, seed=0):
    """A linear map trained so songs land near others by the same artist and in the same genre.

    `keep` pulls it towards leaving CLAP's own similarities alone.
    """
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    mean = x.mean(0)
    X = torch.tensor(unit(x - mean), device=dev)
    _, g = np.unique(genre, return_inverse=True)
    _, a = np.unique(artist, return_inverse=True)
    G, A = torch.tensor(g, device=dev), torch.tensor(a, device=dev)
    by_artist = [np.flatnonzero(a == i) for i in range(a.max() + 1)]
    _, _, v = torch.linalg.svd(X - X.mean(0), full_matrices=False)
    W = v[:dim].T.clone().requires_grad_(True)
    opt = torch.optim.AdamW([W], lr=1e-3, weight_decay=0.0)

    def supcon(sim, same):
        eye = torch.eye(len(sim), device=dev, dtype=torch.bool)
        same = same & ~eye
        logp = sim - torch.logsumexp(sim.masked_fill(eye, -1e9), 1, keepdim=True)
        ok = same.any(1)
        return -((logp * same).sum(1)[ok] / same.sum(1)[ok]).mean()

    for _ in range(steps):
        idx = np.concatenate([rng.choice(by_artist[i], min(3, len(by_artist[i])), replace=False)
                              for i in rng.choice(len(by_artist), min(250, len(by_artist)), replace=False)])
        x_ = X[idx]
        z = torch.nn.functional.normalize(x_ @ W, dim=1)
        sim = z @ z.T
        loss = artist_weight * supcon(sim / 0.1, A[idx][:, None] == A[idx]) \
            + (1 - artist_weight) * supcon(sim / 0.1, G[idx][:, None] == G[idx]) \
            + keep * ((sim - x_ @ x_.T) ** 2).mean() * 10
        opt.zero_grad()
        loss.backward()
        opt.step()
    return mean, W.detach().cpu().numpy()


def labels(rows):
    return (np.array([r[k] for r in rows]) for k in ("genre", "apple_genre", "lead"))


class Bench:
    """Scores vectors on songs by artists left out of fitting. Uses a different split from
    run_eval.py, so the settings picked here are not picked on the songs reported there."""

    def __init__(self, rows):
        self.genre, self.apple, self.artist = labels(rows)
        self.held = holdout(self.genre, self.artist, seed=1)
        print(f"\n{len(rows)} songs, {self.held.sum()} held out\n{'':34s} {'genre@10':>9s} {'apple@10':>9s} {'artist@10':>9s}")

    def score(self, name, v):
        v, h = unit(v.astype(np.float32)), self.held
        top = neighbours(v[h], v, self.artist[h], self.artist, 10)
        print(f"{name:34s} {precision(self.genre[h], self.genre, top).mean():9.3f} "
              f"{precision(self.apple[h], self.apple, top).mean():9.3f} "
              f"{artist_recall(v[h], v, np.flatnonzero(h), self.artist):9.3f}", flush=True)


def main():
    if (DATA / "sample").exists():
        rows, vecs = load_raw(tuple(MODELS), DATA / "sample")
        bench = Bench(rows)
        for name, x in vecs.items():
            bench.score(name, x)

    rows, vecs = load_raw((MODEL,))
    bench, x = Bench(rows), vecs[MODEL]
    tr, genre, artist = ~bench.held, bench.genre, bench.artist
    bench.score(MODEL, x)
    bench.score("centred", x - x[tr].mean(0))
    for dim, shrink in ((128, 0.1), (128, 0.3)):
        mean, w = lda(x[tr], artist[tr], dim, shrink)
        bench.score(f"lda {dim} dims, shrink {shrink}", (x - mean) @ w)
    for aw, keep in ((0.0, 0.0), (0.2, 0.3), (0.5, 0.0), (0.5, 0.3), (0.5, 1.0), (0.8, 0.3), (1.0, 0.0)):
        mean, w = contrastive(x[tr], genre[tr], artist[tr], artist_weight=aw, keep=keep)
        bench.score(f"contrastive artist {aw}, keep {keep}", unit(x - mean) @ w)


if __name__ == "__main__":
    main()
