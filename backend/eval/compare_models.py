"""Which CLAP checkpoint, and which projection on top of it, finds the best neighbours?

A fifth of the artists in every genre are held out. Projections are fitted on the rest
and scored on songs by artists they have never heard.

    python -m eval.compare_models
"""
import numpy as np
import torch

from app.ranking import unit
from app.sound import features
from eval.metrics import artist_recall, neighbours, precision
from pipeline import dataset
from pipeline.embed import MODELS
from pipeline.harvest import DATA
from pipeline.raw import load_raw


def holdout(genre, artist, share=0.2, seed=42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    held = set()
    for g in np.unique(genre):
        names = np.unique(artist[genre == g])
        held |= set(rng.choice(names, max(1, round(len(names) * share)), replace=False))
    return np.isin(artist, list(held))


def contrastive(x, genre, artist, theme, dim=256, steps=1500, artist_weight=0.5, genre_weight=0.5, theme_weight=0.5, keep=1.0, seed=0):
    """A linear map trained so songs land near others by the same artist, in the same genre, and
    of the same mood where we know it (theme is "" where we don't).

    `keep` pulls it towards leaving the input's own similarities alone.
    """
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    X = torch.tensor(x, device=dev)
    A, G, T = (torch.tensor(np.unique(v, return_inverse=True)[1], device=dev) for v in (artist, genre, theme))
    by_artist = [np.flatnonzero(artist == a) for a in np.unique(artist)]
    by_theme = [np.flatnonzero(theme == t) for t in np.unique(theme) if t]
    _, v = torch.linalg.eigh(torch.cov(X.T))
    W = v.flip(1)[:, :dim].clone().requires_grad_(True)
    opt = torch.optim.AdamW([W], lr=1e-3, weight_decay=0.0)

    def supcon(sim, same, skip=None):
        out = torch.eye(len(sim), device=dev, dtype=torch.bool)
        if skip is not None:
            out |= skip
        same = same & ~out
        logp = sim - torch.logsumexp(sim.masked_fill(out, -1e9), 1, keepdim=True)
        ok = same.any(1)
        return -((logp * same).sum(1)[ok] / same.sum(1)[ok]).mean()

    pairs = lambda labels, idx: labels[idx][:, None] == labels[idx]
    for _ in range(steps):
        idx = np.concatenate([rng.choice(by_artist[i], min(3, len(by_artist[i])), replace=False)
                              for i in rng.choice(len(by_artist), min(250, len(by_artist)), replace=False)])
        z = torch.nn.functional.normalize(X[idx] @ W, dim=1)
        sim = z @ z.T
        loss = artist_weight * supcon(sim / 0.1, pairs(A, idx)) + genre_weight * supcon(sim / 0.1, pairs(G, idx)) \
            + keep * ((sim - X[idx] @ X[idx].T) ** 2).mean() * 10
        if theme_weight and by_theme:
            idx = np.concatenate([rng.choice(m, min(60, len(m)), replace=False) for m in by_theme])
            z = torch.nn.functional.normalize(X[idx] @ W, dim=1)
            # Two songs by one artist would teach it the artist, not the mood.
            loss = loss + theme_weight * supcon(z @ z.T / 0.1, pairs(T, idx), skip=pairs(A, idx))
        opt.zero_grad()
        loss.backward()
        opt.step()
    return W.detach().cpu().numpy()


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

    d = dataset.load()
    bench = Bench(d.rows)
    tr = ~bench.held
    c = dataset.centres(d, tr)
    clap, effnet = unit(d.clap - c["clap_mean"]), unit(d.effnet - c["effnet_mean"])
    both = features(d.clap, d.effnet, c)
    for name, x in (("clap", clap), ("effnet", effnet), ("both", both)):
        bench.score(name, x)
        bench.score(f"{name}, projected", x @ contrastive(x[tr], d.genre[tr], d.artist[tr], d.theme[tr]))
    for aw, gw, tw, keep in ((0.5, 0.5, 0, 1), (0.5, 0.5, 1, 1), (0.5, 1, 0.5, 1), (0.25, 1, 0.5, 1), (0.5, 0.5, 0.5, 0.3), (0.5, 0.5, 0.5, 3)):
        w = contrastive(both[tr], d.genre[tr], d.artist[tr], d.theme[tr], artist_weight=aw, genre_weight=gw, theme_weight=tw, keep=keep)
        bench.score(f"artist {aw}, genre {gw}, theme {tw}, keep {keep}", both @ w)


if __name__ == "__main__":
    main()
