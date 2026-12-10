# Seedwave

Content-based music recommender: one seed song in, 10 similar songs out, ranked by CLAP audio embeddings. No Spotify recommendation API.

## Stack
- backend/app: FastAPI, with CLAP as 8-bit ONNX (no torch: it has to fit Vercel's 500 MB function limit)
- backend/pipeline: builds the catalog with the full CLAP model in torch, umap-learn. Python 3.11, venv at backend/.venv
- frontend/: Next.js (App Router, TypeScript), Tailwind, three.js for the map
- Deploy: one Vercel project, two services (vercel.json). The site is at /, the API at /api.
- Local DB: docker compose (pgvector/pgvector:pg16). Without DATABASE_URL the API searches backend/data in memory, which is what production does.

## Data source
Apple iTunes Search API (no key). **Not Deezer**: Deezer is closed in India (`api.deezer.com/infos` says `open: false`) and returns empty previews there.
- Artists are hand-picked per genre in backend/pipeline/genres.py; genre labels are for evaluation and for vibe searches that name a genre, never for song-to-song ranking.
- Stay under ~20 requests/minute. Apple answers 403 when paced faster.
- Every song shown links back to Apple Music, with "previews courtesy of iTunes".

## Rules
- Never write audio to disk. Previews are decoded in memory, embedded and dropped.
- Every long job checkpoints to backend/data/ and can resume.
- Embeddings are 512-dim, L2-normalised, float32.
- Run Python from backend/ with -X utf8 (Windows consoles choke on song titles otherwise).
- Secrets live in .env, and .env.example lists every variable.
