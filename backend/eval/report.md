# How good are the matches?

11,134 songs, 40 genres, 820 artists. Scored on 2,236 songs by 164 artists the projection never saw. Songs by the query's own artist never count as a match.

| | Same genre in top 10 | 95% interval | Same Apple genre in top 10 | Own artist in top 10 |
|---|---|---|---|---|
| Random songs | 2.4% | 2.2% to 2.6% | 4.3% |  |
| CLAP as is | 40.6% | 37.2% to 44.0% | 32.3% | 16.4% |
| CLAP + projection | 46.8% | 43.0% to 50.7% | 35.6% | 17.2% |

The projection adds 6.2 points (95% interval 5.1 to 7.4).

## By genre

| Genre | CLAP as is | With projection | Most often mistaken for |
|---|---|---|---|
| Classical | 81% | 86% | Film Score, Jazz |
| Afrobeats | 75% | 83% | Reggae, Latin |
| Lo-fi | 77% | 81% | Jazz, Ambient |
| Odia | 65% | 76% | Bollywood, Telugu |
| Hip-Hop | 72% | 75% | Soul & Funk, Lo-fi |
| Phonk | 54% | 68% | Dubstep & Bass, EDM |
| Blues | 51% | 66% | Soul & Funk, Country |
| Synthwave | 51% | 64% | Phonk, Techno |
| Reggae | 61% | 62% | Soul & Funk, Latin |
| Jazz | 52% | 58% | Classical, Soul & Funk |
| Folk | 51% | 55% | Indie, Rock |
| Trap | 47% | 54% | Drill, R&B |
| Punk & Emo | 42% | 50% | Anime & J-Pop, Rock |
| Punjabi | 36% | 50% | Bollywood, Ghazal & Sufi |
| Techno | 40% | 49% | House, EDM |
| Indian Classical | 40% | 48% | Ghazal & Sufi, Game OST |
| K-Pop | 37% | 47% | EDM, Anime & J-Pop |
| Anime & J-Pop | 38% | 46% | Punk & Emo, K-Pop |
| Metal | 40% | 43% | Punk & Emo, Rock |
| Ambient | 36% | 42% | Classical, Techno |
| Dubstep & Bass | 35% | 42% | EDM, Drum & Bass |
| Rock | 33% | 40% | Folk, Metal |
| Country | 33% | 39% | Folk, Pop |
| Indie | 29% | 38% | Folk, Pop |
| Soul & Funk | 27% | 37% | Blues, Reggae |
| EDM | 25% | 35% | Dubstep & Bass, Pop |
| Drill | 35% | 34% | Trap, Afrobeats |
| Indian Indie | 30% | 34% | Bollywood, K-Pop |
| House | 37% | 33% | Techno, EDM |
| R&B | 28% | 33% | Pop, Afrobeats |
| Drum & Bass | 20% | 33% | Dubstep & Bass, House |
| Bollywood | 31% | 32% | Odia, Ghazal & Sufi |
| Film Score | 30% | 32% | Classical, Ambient |
| Latin | 21% | 31% | Pop, Afrobeats |
| Game OST | 30% | 29% | Film Score, Classical |
| Ghazal & Sufi | 25% | 29% | Indian Classical, Telugu |
| Pop | 21% | 25% | Indie, K-Pop |
| Desi Hip-Hop | 27% | 24% | Punjabi, Drill |
| Tamil | 16% | 16% | Bollywood, Ghazal & Sufi |
| Telugu | 11% | 16% | Bollywood, Odia |

## Typing a genre name

Searching for "<genre> music" returns that genre 26% of the time with plain CLAP text vectors, and 36% after subtracting the average prompt. Chance is 2%.
