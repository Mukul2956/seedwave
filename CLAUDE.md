# Seedwave

Content-based music recommender: one seed song in, 10 similar songs out, ranked by CLAP audio embeddings. No Spotify recommendation API.

## Stack
- backend/: Python 3.11 (venv at backend/.venv), FastAPI, transformers CLAP, PyAV for decoding, psycopg 3 + pgvector, umap-learn, pytest
- frontend/: Next.js (App Router, TypeScript), Tailwind, three.js for the map
- Local DB: docker compose (pgvector/pgvector:pg16). Without DATABASE_URL the API searches data/ in memory instead.

## Data source
Apple iTunes Search API (no key). **Not Deezer**: Deezer is closed in India (`api.deezer.com/infos` says `open: false`) and returns empty previews there.
- Artists are hand-picked per genre in backend/pipeline/genres.py; genre labels are for evaluation and for vibe searches that name a genre, never for song-to-song ranking.
- Stay under ~20 requests/minute. Apple answers 403 when paced faster.
- Every song shown links back to Apple Music, with "previews courtesy of iTunes".

## Rules
- Never write audio to disk. Previews are decoded in memory, embedded and dropped.
- Every long job checkpoints to data/ and can resume.
- Embeddings are 512-dim, L2-normalised, float32.
- Run Python from backend/ with -X utf8 (Windows consoles choke on song titles otherwise).
- Secrets live in .env, and .env.example lists every variable.
