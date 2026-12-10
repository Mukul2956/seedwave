# Seedwave

Pick one song and get ten that sound like it. Or describe a sound, like *dark drift phonk with heavy cowbell*.

Spotify closed its recommendation and audio-analysis endpoints to new apps, so Seedwave doesn't use them. It listens to the music itself: every song is turned into a vector by an audio model, and songs that sound alike end up close together.

![A playlist forming on the map](docs/playlist.png)
![The map of 11,134 songs](docs/map.png)

## Results

11,134 songs, 40 genres, 820 artists. Scored on songs by 164 artists the model never saw in training. Songs by the same artist never count as a match.

| | Share of the top 10 in the same genre |
|---|---|
| Random songs | 2.4% |
| CLAP as is | 40.6% |
| **CLAP + trained projection** | **46.8%** |

The projection adds 6.2 points (95% interval 5.1 to 7.4). Many of the 40 genres overlap, so the misses are usually neighbours: house for techno, drill for trap. It does best on classical (86%), Afrobeats (83%) and lo-fi (81%), and worst on Tamil and Telugu film music (16% each), which it confuses with Bollywood. [Full report](backend/eval/report.md).

## How it works

```mermaid
flowchart LR
  subgraph offline [Built once]
    A[iTunes Search API<br>30 s previews] --> B[CLAP<br>audio model] --> C[Trained<br>projection] --> D[(Song<br>vectors)]
    C --> E[UMAP<br>2D map]
  end
  subgraph live [On each request]
    F[Next.js + three.js] --> G[FastAPI]
    G -- nearest songs --> D
    G -- new song or text --> S[CLAP<br>8-bit ONNX]
  end
  E --> F
```

- **Listening.** Each preview is split into three 10-second windows, and CLAP turns them into one 512-number vector. Audio is decoded in memory and never saved.
- **Projection.** A linear layer trained with a contrastive loss on artists and genres. It sharpens CLAP's sense of what "similar" means.
- **Playlists.** The 60 nearest songs are reranked for variety (maximal marginal relevance), with at most two per artist. Two songs can be blended, or joined by a journey that steps from one sound to the other.
- **Text search.** CLAP puts words and sound in the same space. If the text names a genre, the search stays inside it.
- **The map.** Every point is a song, drawn in WebGL with custom shaders. The playing song's loudness ripples outward from where it sits.

Songs outside the catalog work too: Seedwave fetches the preview and listens to it on the spot.

## What went wrong, and what it taught me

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
uvicorn app.main:app                               # the first text search downloads CLAP, 127 MB

# Web app, on http://localhost:3000
cd frontend
npm install && npm run dev
```

That searches in memory. To use Postgres: copy `.env.example` to `.env`, run `docker compose up -d`, then `python -m pipeline.load_db` from `backend/`.

<details>
<summary>Rebuild the catalog, evaluate, test</summary>

From `backend/`:

```bash
python -m pipeline.harvest     # about 45 minutes: Apple allows 20 requests a minute
python -m pipeline.embed       # about 25 minutes on a laptop RTX 3050
python -m pipeline.build
python -m eval.run_eval
pytest                         # add -m slow to test the real model
```

To add a genre, add its artists to `pipeline/genres.py` and run the first three again. Finished work is skipped.
</details>

## Deploy

Import the repo into [Vercel](https://vercel.com/new) and press Deploy. `vercel.json` sets up the site and the API as one project. No environment variables are needed.

## Data

Previews, covers and song details come from Apple's iTunes Search API, and every song links to Apple Music. Previews are provided courtesy of iTunes. This is a portfolio project: check Apple's API terms before any commercial use.
