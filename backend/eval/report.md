# How good are the matches?

34,406 songs, 41 genres, 3,684 artists. Scored on 9,067 songs by 795 artists the projection never saw. Songs by the query's own artist never count as a match.

## By sound alone

| | Same genre in top 10 | 95% interval | Same Apple genre in top 10 | Own artist in top 10 |
|---|---|---|---|---|
| Random songs | 10.2% | 9.2% to 11.1% | 6.2% |  |
| CLAP as is | 38.1% | 35.7% to 40.4% | 27.7% | 12.7% |
| CLAP + projection | 40.8% | 38.4% to 43.3% | 29.3% | 14.6% |
| CLAP + mood model + projection | 43.1% | 40.6% to 45.6% | 30.3% | 14.6% |
| The app | 63.7% | 60.3% to 67.0% | 44.9% | 50.7% |

The last row beats CLAP by 25.6 points (95% interval 23.8 to 27.4).

## Within the seed's language

The app only suggests songs in the seed's language. Without that rule, this is how often it would stay there:

| Language | Songs | Same language in top 10, no rule | Same genre in top 10, with the rule |
|---|---|---|---|
| English | 12,552 | 87% | 64% |
| Hindi | 12,284 | 84% | 80% |
| Tamil | 1,587 | 44% | 75% |
| Telugu | 1,549 | 33% | 76% |
| Punjabi | 1,523 | 43% | 72% |
| Odia | 1,403 | 64% | 85% |
| Spanish | 457 | 62% | 90% |
| Japanese | 299 | 53% | 92% |
| Korean | 294 | 81% | 84% |
| Yoruba | 161 | 49% | 94% |

## Mood

Songs on albums like "Ultimate Bollywood Love Songs" have a known mood. For a Hindi one, this many of its 10 nearest Hindi songs of known mood share it:

| | Devotional | Love | Party | Sad |
|---|---|---|---|---|
| Random songs | 56% | 28% | 7% | 10% |
| CLAP as is | 75% | 57% | 52% | 21% |
| CLAP + projection | 79% | 57% | 54% | 20% |
| CLAP + mood model + projection | 83% | 60% | 55% | 21% |
| The app | 89% | 80% | 67% | 33% |

## Language of songs from outside the catalog

Those get an estimate rather than Whisper. It agrees with Whisper on 84% of the held-out songs, 92% of the Hindi ones, 88% of the English ones, 56% of the Punjabi ones, 67% of the Tamil ones.

## By genre

| Genre | CLAP as is | The app | Most often mistaken for |
|---|---|---|---|
| Lo-fi | 84% | 100% |  |
| Afrobeats | 64% | 98% | Punjabi, R&B |
| Techno | 58% | 98% | Ambient, Dubstep & Bass |
| Classical | 66% | 96% | Film Score, Ambient |
| Blues | 39% | 92% | Country, Rock |
| Hip-Hop | 61% | 92% | Desi Hip-Hop, R&B |
| Synthwave | 36% | 91% | Phonk, Ambient |
| Phonk | 46% | 90% | Punk & Emo, House |
| Punk & Emo | 49% | 89% | Rock, Metal |
| K-Pop | 40% | 88% | Pop, EDM |
| EDM | 62% | 84% | Pop, House |
| Bollywood | 47% | 78% | Tamil, Telugu |
| Ambient | 32% | 77% | Classical, Game OST |
| Trap | 38% | 77% | Drill, R&B |
| Indian Classical | 41% | 74% | Ghazal & Sufi, Bollywood |
| Jazz | 41% | 74% | Pop, Soul & Funk |
| Country | 36% | 72% | Folk, Pop |
| Metal | 45% | 71% | Rock, Punk & Emo |
| Reggae | 41% | 66% | Latin, EDM |
| Ghazal & Sufi | 21% | 64% | Bollywood, Devotional |
| Rock | 34% | 64% | Pop, Punk & Emo |
| Drill | 48% | 64% | Trap, Hip-Hop |
| Latin | 27% | 63% | Afrobeats, Desi Hip-Hop |
| Devotional | 46% | 60% | Bollywood, Odia |
| Desi Hip-Hop | 28% | 60% | Bollywood, Punjabi |
| Film Score | 38% | 59% | Game OST, Ambient |
| Folk | 29% | 58% | Country, Indian Indie |
| Anime & J-Pop | 34% | 58% | Indian Indie, Punk & Emo |
| Dubstep & Bass | 31% | 58% | EDM, Phonk |
| Odia | 26% | 55% | Bollywood, Devotional |
| Drum & Bass | 8% | 51% | EDM, Phonk |
| Punjabi | 32% | 51% | Bollywood, Desi Hip-Hop |
| Soul & Funk | 26% | 49% | Pop, Blues |
| House | 17% | 48% | EDM, Techno |
| Pop | 34% | 42% | Bollywood, Soul & Funk |
| Tamil | 15% | 42% | Bollywood, Telugu |
| Game OST | 12% | 39% | Film Score, Ambient |
| Telugu | 14% | 35% | Bollywood, Tamil |
| R&B | 22% | 34% | Pop, Trap |
| Indie | 17% | 34% | Folk, Pop |
| Indian Indie | 12% | 24% | Bollywood, Pop |

## Typing a genre name

Searching for "<genre> music" returns that genre 16% of the time with plain CLAP text vectors, and 28% after subtracting the average prompt. Chance is 2%.
