"""Phase 6 - how good are the matches? Writes eval/report.md.

    python -m eval.run_eval

Two rules keep the numbers honest. A fifth of the artists are held out: the projection is
refitted without them, so it is scored only on songs by artists it has never heard. And a
song by the query's own artist never counts as a match.
"""
from collections import Counter
from pathlib import Path

import numpy as np

from app.clap import Clap
from app.ranking import unit
from eval.compare_models import contrastive, holdout
from eval.metrics import artist_recall, neighbours, precision
from pipeline.build import HEAD, MOODS, THINGS
from pipeline.embed import MODEL
from pipeline.genres import GENRES
from pipeline.raw import load_raw

K = 10


def interval(values: np.ndarray, artist: np.ndarray, n: int = 1000) -> tuple[float, float]:
    """95% interval, resampling artists rather than songs: songs by one artist are not independent."""
    rng = np.random.default_rng(0)
    groups = [values[artist == a] for a in np.unique(artist)]
    sums, sizes = np.array([g.sum() for g in groups]), np.array([len(g) for g in groups])
    picks = rng.integers(0, len(groups), (n, len(groups)))
    return tuple(np.percentile(sums[picks].sum(1) / sizes[picks].sum(1), [2.5, 97.5]))


def main():
    rows, vecs = load_raw((MODEL,))
    clap = unit(vecs[MODEL].astype(np.float32))
    genre = np.array([r["genre"] for r in rows])
    apple = np.array([r["apple_genre"] for r in rows])
    artist = np.array([r["lead"] for r in rows])
    held = holdout(genre, artist)
    q_row = np.flatnonzero(held)

    mean, matrix = contrastive(clap[~held], genre[~held], artist[~held], **HEAD)
    spaces = {"CLAP as is": clap, "CLAP + projection": unit((clap - mean) @ matrix)}

    rng = np.random.default_rng(0)
    rand = rng.integers(0, len(rows), (held.sum(), K))
    lines = [("Random songs", precision(genre[held], genre, rand), precision(apple[held], apple, rand).mean(), None)]
    tops = {}
    for name, v in spaces.items():
        top = tops[name] = neighbours(v[held], v, artist[held], artist, K)
        lines.append((name, precision(genre[held], genre, top), precision(apple[held], apple, top).mean(),
                      artist_recall(v[held], v, q_row, artist)))

    md = [
        "# How good are the matches?", "",
        f"{len(rows):,} songs, {len(set(genre))} genres, {len(set(artist))} artists. Scored on "
        f"{held.sum():,} songs by {len(set(artist[held]))} artists the projection never saw. "
        "Songs by the query's own artist never count as a match.", "",
        "| | Same genre in top 10 | 95% interval | Same Apple genre in top 10 | Own artist in top 10 |",
        "|---|---|---|---|---|",
    ]
    for name, p, ap, ar in lines:
        lo, hi = interval(p, artist[held])
        md.append(f"| {name} | {p.mean():.1%} | {lo:.1%} to {hi:.1%} | {ap:.1%} | {'' if ar is None else f'{ar:.1%}'} |")

    best = tops["CLAP + projection"]
    raw, proj = lines[1][1], lines[2][1]
    lo, hi = interval(proj - raw, artist[held])
    md += ["", f"The projection adds {100 * (proj - raw).mean():.1f} points (95% interval {100 * lo:.1f} to {100 * hi:.1f})."]
    per = sorted(((g, raw[genre[held] == g].mean(), proj[genre[held] == g].mean()) for g in GENRES if (genre[held] == g).any()),
                 key=lambda r: -r[2])
    md += ["", "## By genre", "", "| Genre | CLAP as is | With projection | Most often mistaken for |", "|---|---|---|---|"]
    for g, a, b in per:
        wrong = Counter(x for x in genre[best[genre[held] == g]].ravel() if x != g).most_common(2)
        md.append(f"| {GENRES[g]['name']} | {a:.0%} | {b:.0%} | {', '.join(GENRES[w]['name'] for w, _ in wrong)} |")

    model = Clap()
    prompts = [f"{m} {t}" for m in MOODS for t in THINGS] + [f"{g['name']} music" for g in GENRES.values()]
    text_mean = np.mean([model.embed_text(p) for p in prompts], 0)
    asked = np.stack([model.embed_text(f"{GENRES[g]['name']} music") for g in GENRES])
    hits = {}
    for name, t in (("as is", asked), ("centred", unit(asked - text_mean))):
        top = np.argsort(-(t @ clap.T), axis=1)[:, :K]
        hits[name] = np.mean([(genre[row] == g).mean() for g, row in zip(GENRES, top)])
    md += ["", "## Typing a genre name", "",
           f"Searching for \"<genre> music\" returns that genre {hits['as is']:.0%} of the time with plain CLAP text vectors, "
           f"and {hits['centred']:.0%} after subtracting the average prompt. "
           f"Chance is {1 / len(GENRES):.0%}."]

    Path(__file__).with_name("report.md").write_text("\n".join(md) + "\n", "utf8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
