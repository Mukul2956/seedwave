"""Load data/ into Postgres. Needs DATABASE_URL.

    python -m pipeline.load_db
"""
import os
import time
from pathlib import Path

import numpy as np
import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

from app.store import DATA, PgStore, load_songs, load_vectors

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
DROP TABLE IF EXISTS tracks;
CREATE TABLE tracks (
    id bigint PRIMARY KEY,
    title text NOT NULL, artist text NOT NULL, lead text NOT NULL, album text,
    cover text, preview text NOT NULL, link text,
    genre text, language text, year int, color text, peaks smallint[],
    x real, y real,
    clap vector({clap}) NOT NULL,
    sound vector({sound}) NOT NULL,
    created_at timestamptz DEFAULT now()
);
"""
INDEXES = """
CREATE INDEX ON tracks USING hnsw (clap vector_cosine_ops);
CREATE INDEX ON tracks USING hnsw (sound vector_cosine_ops);
CREATE INDEX ON tracks (lead);
"""
COLS = ["id", "title", "artist", "lead", "album", "cover", "preview", "link", "genre", "language", "year", "color", "peaks", "x", "y"]


def main():
    url = os.environ["DATABASE_URL"]
    songs, vecs = load_songs(), load_vectors()
    with psycopg.connect(url) as conn:
        conn.execute(SCHEMA.format(clap=vecs["clap"].shape[1], sound=vecs["sound"].shape[1]))
        register_vector(conn)
        with conn.cursor().copy(f"COPY tracks ({', '.join(COLS)}, clap, sound) FROM STDIN WITH (FORMAT BINARY)") as copy:
            copy.set_types(["int8", "text", "text", "text", "text", "text", "text", "text", "text", "text", "int4", "text",
                            "int2[]", "float4", "float4", "vector", "vector"])
            for s, c, v in zip(songs, vecs["clap"], vecs["sound"]):
                copy.write_row([*(s.get(k) for k in COLS), c, v])
        conn.execute(INDEXES)
        conn.execute("ANALYZE tracks")

    store = PgStore(url)
    rng, times = np.random.default_rng(0), []
    for i in rng.integers(0, len(songs), 21):
        t = time.perf_counter()
        store.search("sound", vecs["sound"][i], 50)
        times.append((time.perf_counter() - t) * 1000)
    print(f"{store.count()} rows; 50 nearest takes {np.percentile(times[1:], 95):.1f} ms at p95")


if __name__ == "__main__":
    main()
