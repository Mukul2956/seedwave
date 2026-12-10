"""Vector search over the catalog, in Postgres (pgvector) or in memory.

Both stores answer search(column, vector, n) with the n nearest songs as dicts carrying
a cosine `score`, plus their vectors, optionally from some genres or languages only. Two
columns are searchable:

    clap   raw CLAP vectors, which share a space with text - used for vibe search
    sound  CLAP and mood vectors after the projection in data/projection.npz - song to song

They are stored as 8-bit integers, a quarter of the size, which changes no result worth noticing.
"""
import gzip
import json
from pathlib import Path

import numpy as np

from app.ranking import norm, unit

DATA = Path(__file__).resolve().parents[1] / "data"
FIELDS = ["id", "title", "artist", "lead", "album", "cover", "preview", "link", "genre",
          "language", "year", "color", "peaks", "x", "y"]


def load_songs(data: Path = DATA) -> list[dict]:
    return [json.loads(l) for l in gzip.open(data / "songs.jsonl.gz", "rt", encoding="utf8")]


def load_vectors(data: Path = DATA) -> dict[str, np.ndarray]:
    f = np.load(data / "index.npz")
    return {k: unit(f[k].astype(np.float32)) for k in ("clap", "sound")}


class MemoryStore:
    """Exact search. Ten thousand songs take a few milliseconds."""

    def __init__(self, songs: list[dict], vectors: dict[str, np.ndarray]):
        self.songs, self.vectors = songs, vectors
        self.row = {s["id"]: i for i, s in enumerate(songs)}
        self.tags = {k: np.array([s[k] for s in songs]) for k in ("genre", "language")}

    def count(self) -> int:
        return len(self.songs)

    def get(self, song_id: int) -> dict | None:
        i = self.row.get(song_id)
        return None if i is None else {f: self.songs[i].get(f) for f in FIELDS}

    def vector(self, column: str, song_id: int) -> np.ndarray:
        return self.vectors[column][self.row[song_id]]

    def search(self, column: str, vec: np.ndarray, n: int, **only: list[str]) -> tuple[list[dict], np.ndarray]:
        """`only` is genre=[...] or language=[...]; an empty list allows everything."""
        m = self.vectors[column]
        sims = m @ vec
        inside = np.ones(len(sims), bool)
        for tag, values in only.items():
            if values:
                inside &= np.isin(self.tags[tag], values)
        sims = np.where(inside, sims, -2)
        n = min(n, int(inside.sum()))
        if not n:
            return [], m[:0]
        top = np.argpartition(-sims, n - 1)[:n]
        top = top[np.argsort(-sims[top])]
        hits = [{**{f: self.songs[i].get(f) for f in FIELDS}, "score": float(sims[i])} for i in top]
        return hits, m[top]

    def find(self, q: str, n: int) -> list[dict]:
        words = [norm(w) for w in q.split() if norm(w)]
        hits = []
        for s in self.songs:
            text = norm(s["title"]) + " " + norm(s["artist"])
            if words and all(w in text for w in words):
                hits.append({f: s.get(f) for f in FIELDS})
                if len(hits) == n:
                    break
        return hits


class PgStore:
    """The same contract, served by the HNSW indexes pipeline/load_db.py builds."""

    def __init__(self, url: str):
        from pgvector.psycopg import register_vector
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        def setup(conn):
            register_vector(conn)
            conn.row_factory = dict_row
            conn.execute("SET hnsw.ef_search = 120")
            # Keep scanning when a genre filter throws most candidates away.
            conn.execute("SET hnsw.iterative_scan = strict_order")
            conn.commit()

        self.pool = ConnectionPool(url, min_size=1, max_size=6, configure=setup)
        self.cols = ", ".join(FIELDS)

    def _rows(self, sql: str, args=()) -> list[dict]:
        with self.pool.connection() as conn:
            return conn.execute(sql, args).fetchall()

    def count(self) -> int:
        return self._rows("SELECT count(*) AS n FROM tracks")[0]["n"]

    def get(self, song_id: int) -> dict | None:
        rows = self._rows(f"SELECT {self.cols} FROM tracks WHERE id = %s", (song_id,))
        return rows[0] if rows else None

    def vector(self, column: str, song_id: int) -> np.ndarray:
        assert column in ("clap", "sound")
        v = self._rows(f"SELECT {column} AS v FROM tracks WHERE id = %s", (song_id,))[0]["v"]
        return v.to_numpy()

    def search(self, column: str, vec: np.ndarray, n: int, **only: list[str]) -> tuple[list[dict], np.ndarray]:
        assert column in ("clap", "sound") and set(only) <= {"genre", "language"}
        only = {tag: values for tag, values in only.items() if values}
        where = " AND ".join(f"{tag} = ANY(%s)" for tag in only) or "true"
        rows = self._rows(
            f"SELECT {self.cols}, {column} AS v, 1 - ({column} <=> %s) AS score FROM tracks "
            f"WHERE {where} ORDER BY {column} <=> %s LIMIT %s",
            (vec, *only.values(), vec, n),
        )
        vecs = np.array([r.pop("v").to_numpy() for r in rows], np.float32)
        return rows, vecs

    def find(self, q: str, n: int) -> list[dict]:
        words = q.split()
        where = " AND ".join(["(title || ' ' || artist) ILIKE %s"] * len(words)) or "false"
        return self._rows(f"SELECT {self.cols} FROM tracks WHERE {where} LIMIT %s",
                          [f"%{w}%" for w in words] + [n])
