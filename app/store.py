"""Simpan chunk + embedding di SQLite dan cari yang paling mirip per sesi."""
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.chunks import Chunk

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    session_id TEXT NOT NULL,
    doc_name TEXT NOT NULL,
    page INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_session ON chunks(session_id);
"""


@dataclass(frozen=True)
class SearchResult:
    doc_name: str
    page: int
    text: str
    score: float


def connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.executescript(_SCHEMA)
    return conn


def save_chunks(
    conn: sqlite3.Connection,
    session_id: str,
    doc_name: str,
    chunks: list[Chunk],
    vectors: np.ndarray,
) -> int:
    vectors = np.asarray(vectors, dtype=np.float32)
    if len(chunks) != len(vectors):
        raise ValueError("Jumlah chunk dan vector harus sama.")
    with conn:
        conn.executemany(
            "INSERT INTO chunks (session_id, doc_name, page, chunk_index, text, embedding)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (session_id, doc_name, c.page, i, c.text, vectors[i].tobytes())
                for i, c in enumerate(chunks)
            ],
        )
    return len(chunks)


def search(
    conn: sqlite3.Connection,
    session_id: str,
    query_vector: np.ndarray,
    top_k: int = 4,
) -> list[SearchResult]:
    """Cari top_k chunk milik session_id; cosine similarity = dot product vektor unit."""
    rows = conn.execute(
        "SELECT doc_name, page, text, embedding FROM chunks WHERE session_id = ?",
        (session_id,),
    ).fetchall()
    if not rows or top_k <= 0:
        return []
    query = np.asarray(query_vector, dtype=np.float32).reshape(-1)
    matrix = np.stack([np.frombuffer(row[3], dtype=np.float32) for row in rows])
    scores = matrix @ query
    order = np.argsort(-scores)[:top_k]
    return [
        SearchResult(
            doc_name=rows[i][0],
            page=rows[i][1],
            text=rows[i][2],
            score=float(scores[i]),
        )
        for i in order
    ]
