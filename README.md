# Seedwave

**[Try it: seedwaveapp.vercel.app](https://seedwaveapp.vercel.app/)**

Pick one song and get ten that sound like it, in the same language. Or describe a sound, like *dark drift phonk with heavy cowbell*.

Spotify closed its recommendation and audio-analysis endpoints to new apps, so Seedwave doesn't use them. It listens to the music itself: every song is turned into a vector by audio models, and songs that sound alike end up close together.

![A playlist forming on the map](docs/playlist.png)
![The map of 34,406 songs](docs/map.png)

## Results

34,406 songs, 41 genres, about 12,000 of them Hindi. Scored on songs by 795 artists the model never saw in training. Songs by the same artist never count as a match.

| | Share of the top 10 in the same genre |
|---|---|
| Random songs | 10.2% |
| CLAP as is | 38.1% |
| CLAP + mood model, with a trained projection | 43.1% |
| **The app: that, plus the artists' usual style and the song's mood** | **63.7%** |

Over plain CLAP, that is 25.6 points better (95% interval 23.8 to 27.4). Collaborations don't explain it: with every shared credit ruled out too, the app still scores 62.3%.

Mood, for Hindi songs where it is known:

| Share of the top 10 with the same mood | Devotional | Love | Party | Sad |
|---|---|---|---|---|
| Random songs | 56% | 28% | 7% | 10% |
| CLAP as is | 75% | 57% | 52% | 21% |
| **The app** | **89%** | **80%** | **67%** | **33%** |

Sad songs are the weak spot: a sad Hindi ballad and a romantic one sound much the same. [Full report](backend/eval/report.md).

## How it works

```mermaid
flowchart LR
  subgraph offline [Built once]
    A[iTunes Search API<br>30 s previews] --> B[CLAP<br>sound] --> C[Song<br>vectors]
    A --> M[Discogs-EffNet<br>mood and voice] --> C
    A --> W[Whisper<br>language] --> D[(Catalog)]
    C --> D
    C --> E[UMAP<br>2D map]
  end
  subgraph live [On each request]
    F[Next.js + three.js] --> G[FastAPI]
    G -- nearest songs,<br>same language --> D
    G -- new song or text --> S[CLAP and EffNet<br>ONNX]
  end
  E --> F
```

- **Listening.** Two models hear each preview: CLAP for how it sounds, and Discogs-EffNet for mood. Audio is decoded in memory and never saved.
- **Projection.** A linear layer trained with a contrastive loss on artists, genres and moods. It sharpens the models' sense of what "similar" means.
- **Two more clues.** A 30-second clip can be unlike the rest of its song. So each vector also carries how the song's artists usually sound, and the odds that it is a love, sad, party or devotional song, judged from the audio and from its title.
- **Language.** Whisper says which language each song is sung in, and that is checked against its genre. A playlist stays in its seed's language unless you switch it to any.
- **Playlists.** The 40 nearest songs are reranked for variety (maximal marginal relevance), with at most two per artist. Two songs can be combined: a blend gives each of them half the list, in its own language and leaning towards the other, and a journey steps from one sound to the other.
- **Thumbs.** A thumbs down swaps that song for the next best one and leaves the rest alone. A thumbs up keeps the song and moves the search halfway towards it, so the unrated songs change to ones more like it. Nothing is stored: the link carries the ratings.
- **Shared links.** Each playlist's link has its own preview picture, drawn on request with the covers of its songs.
- **Text search.** CLAP puts words and sound in the same space. If the text names a genre or a language, the search stays inside it.
- **The map.** Every point is a song, drawn in WebGL with custom shaders. The playing song's loudness ripples outward from where it sits.

Songs outside the catalog work too: Seedwave fetches the preview and listens to it on the spot.

## What went wrong, and what it taught me

- **A love song got war songs.** The preview Apple gives for *Tu Jaane Na*, a Bollywood love song, is its drum-heavy part, so the app suggested patriotic and devotional anthems. It heard the clip correctly; the clip was the problem. Artist style and mood fixed it.
- **Similar sound is not the same language.** Left alone, only 43% of a Punjabi song's matches were Punjabi. The models that embed sound don't separate languages well, so a speech model labels each song instead.
- **The obvious model was broken.** `laion/larger_clap_music` is the checkpoint made for music. As loaded by transformers 5, it gives nearly the same vector for any text (cosine similarity 0.999) and scores 5% on audio, close to chance. Its sibling, `larger_clap_music_and_speech`, scores 31% on the same 1,200-song sample.
- **The obvious data source was closed.** Deezer's free previews are blocked in India, so the catalog comes from Apple instead.
- **Threads made it slower, twice.** Audio decoding holds Python's global lock, so 12 threads took 4 s per clip instead of 0.2 s. Moving to processes took embedding from 2.5 to 7 songs a second. Then, on a one-CPU server, the model runtime started 12 threads and they fought over it: one thread takes 1 s, not 11.
- **The model was too big to host for free.** Compressing it to 8 bits and dropping PyTorch brought the API under 500 MB. The audio vectors barely change (cosine similarity 0.999), so nothing had to be recomputed.

## Run it

You need Python 3.11, Node 22 and, for Postgres, Docker.

```bash
# API, on http://localhost:8000
cd backend
python -m venv .venv && .venv/Scripts/activate     # macOS or Linux: source .venv/bin/activate
pip install -r requirements-pipeline.txt
uvicorn app.main:app                               # downloads models on first use, about 230 MB

# Web app, on http://localhost:3000
cd frontend
npm install && npm run dev
```

That searches in memory. To use Postgres: copy `.env.example` to `.env`, run `docker compose up -d`, then `python -m pipeline.load_db` from `backend/`.

<details>
<summary>Rebuild the catalog, evaluate, test</summary>

From `backend/`:

```bash
python -m pipeline.harvest     # a few hours: Apple allows 20 requests a minute
python -m pipeline.embed       # a few hours on a laptop RTX 3050
python -m pipeline.build
python -m eval.run_eval
pytest                         # add -m slow to test the real model
```

To add a genre, add its artists to `pipeline/genres.py` and run the first three again. Finished work is skipped.
</details>

## Deploy

Import the repo into [Vercel](https://vercel.com/new) and press Deploy. `vercel.json` sets up the site and the API as one project. No environment variables are needed. The API runs in Mumbai; to move it, change `regions` in `vercel.json`.

## Data

Previews, covers and song details come from Apple's iTunes Search API, and every song links to Apple Music. Previews are provided courtesy of iTunes. This is a portfolio project: check Apple's API terms before any commercial use.

Models: [CLAP](https://huggingface.co/laion/larger_clap_music_and_speech) by LAION, [Whisper](https://huggingface.co/openai/whisper-small) by OpenAI, and [Discogs-EffNet](https://essentia.upf.edu/models.html) with its mood and voice classifiers by the Music Technology Group at UPF. The last are licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), so non-commercial use only.
