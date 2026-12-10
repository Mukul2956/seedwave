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
from app.language import NAMES, Guesser
from app.ranking import unit
from app.sound import features
from eval.compare_models import holdout
from eval.metrics import artist_recall, neighbours, precision
from pipeline import dataset
from pipeline.build import MOODS, THINGS, language_probe, learn, sound_vectors
from pipeline.genres import GENRES

K = 10


def interval(values: np.ndarray, artist: np.ndarray, n: int = 1000) -> tuple[float, float]:
    """95% interval, resampling artists rather than songs: songs by one artist are not independent."""
    rng = np.random.default_rng(0)
    groups = [values[artist == a] for a in np.unique(artist)]
    sums, sizes = np.array([g.sum() for g in groups]), np.array([len(g) for g in groups])
    picks = rng.integers(0, len(groups), (n, len(groups)))
    return tuple(np.percentile(sums[picks].sum(1) / sizes[picks].sum(1), [2.5, 97.5]))


def same_mood(v: np.ndarray, d: dataset.Dataset, held: np.ndarray, language: str) -> dict[str, float]:
    """For songs whose mood we know: how many of their 10 nearest, among songs whose mood we know, share it."""
    pool = np.flatnonzero((d.theme != "") & (d.language == language))
    q = pool[held[pool]]
    top = pool[neighbours(v[q], v[pool], d.artist[q], d.artist[pool], K)]
    p = precision(d.theme[q], d.theme, top)
    return {t: p[d.theme[q] == t].mean() for t in np.unique(d.theme[q])}


def main():
    d = dataset.load()
    rows, clap, genre, apple, artist = d.rows, d.clap, d.genre, d.apple, d.artist
    tags = np.char.rstrip(d.language, "~")
    held = holdout(genre, artist)
    q_row = np.flatnonzero(held)

    centres = dataset.centres(d, ~held)
    x = features(clap, d.effnet, centres)
    alone = unit(clap - centres["clap_mean"])
    p = learn(x, d, ~held)
    spaces = {
        "CLAP as is": clap,
        "CLAP + projection": unit(alone @ learn(alone, d, ~held, theme_weight=0)["matrix"]),
        "CLAP + mood model + projection": unit(x @ p["matrix"]),
        "The app": sound_vectors(x, d, p)[0],
    }
    names = list(spaces)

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
        f"{len(rows):,} songs, {len(set(genre))} genres, {len(set(artist)):,} artists. Scored on "
        f"{held.sum():,} songs by {len(set(artist[held]))} artists the projection never saw. "
        "Songs by the query's own artist never count as a match.", "",
        "## By sound alone", "",
        "| | Same genre in top 10 | 95% interval | Same Apple genre in top 10 | Own artist in top 10 |",
        "|---|---|---|---|---|",
    ]
    for name, p, ap, ar in lines:
        lo, hi = interval(p, artist[held])
        md.append(f"| {name} | {p.mean():.1%} | {lo:.1%} to {hi:.1%} | {ap:.1%} | {'' if ar is None else f'{ar:.1%}'} |")
    raw, best = lines[1][1], lines[-1][1]
    lo, hi = interval(best - raw, artist[held])
    md += ["", f"The last row beats CLAP by {100 * (best - raw).mean():.1f} points (95% interval {100 * lo:.1f} to {100 * hi:.1f})."]

    # ---- in the seed's language, as the app plays them
    md += ["", "## Within the seed's language", "",
           "The app only suggests songs in the seed's language. Without that rule, this is how often it would stay there:", "",
           "| Language | Songs | Same language in top 10, no rule | Same genre in top 10, with the rule |", "|---|---|---|---|"]
    v, top = spaces[names[-1]], tops[names[-1]]
    for code, n in Counter(tags[tags != ""]).most_common(10):
        mine = held & (d.language == code)
        if mine.sum() < 20:
            continue
        pool = np.flatnonzero(d.language == code)
        inside = pool[neighbours(v[mine], v[pool], artist[mine], artist[pool], K)]
        md.append(f"| {NAMES[code]} | {n:,} | {(tags[top[(d.language == code)[held]]] == code).mean():.0%} "
                  f"| {precision(genre[mine], genre, inside).mean():.0%} |")

    md += ["", "## Mood", "",
           "Songs on albums like \"Ultimate Bollywood Love Songs\" have a known mood. For a Hindi one, this many of its "
           "10 nearest Hindi songs of known mood share it:", ""]
    moods = {name: same_mood(v, d, held, "hi") for name, v in spaces.items()}
    kinds = list(moods[names[0]])
    known = d.theme[(d.theme != "") & (d.language == "hi")]
    md += ["| | " + " | ".join(k.capitalize() for k in kinds) + " |", "|---|" + "---|" * len(kinds),
           "| Random songs | " + " | ".join(f"{(known == k).mean():.0%}" for k in kinds) + " |"]
    md += [f"| {name} | " + " | ".join(f"{m[k]:.0%}" for k in kinds) + " |" for name, m in moods.items()]

    # ---- guessing the language of a song from outside the catalog
    for r, tag in zip(rows, d.language):
        r["language"] = str(tag)
    guesser = Guesser([r for r, h in zip(rows, held) if not h], language_probe(x[~held], d.language[~held]))
    said = np.array([guesser.guess(x[i], rows[i]["artist"], rows[i]["apple_genre"]) for i in q_row])
    md += ["", "## Language of songs from outside the catalog", "",
           f"Those get an estimate rather than Whisper. It agrees with Whisper on {(said == tags[q_row]).mean():.0%} of the held-out songs"
           + "".join(f", {(said[tags[q_row] == c] == c).mean():.0%} of the {NAMES[c]} ones" for c in ("hi", "en", "pa", "ta")) + "."]

    per = sorted(((g, raw[genre[held] == g].mean(), best[genre[held] == g].mean()) for g in GENRES if (genre[held] == g).any()),
                 key=lambda r: -r[2])
    md += ["", "## By genre", "", "| Genre | CLAP as is | The app | Most often mistaken for |", "|---|---|---|---|"]
    for g, a, b in per:
        wrong = Counter(x for x in genre[top[genre[held] == g]].ravel() if x != g).most_common(2)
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
