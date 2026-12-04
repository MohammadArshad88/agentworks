"""Local vector store backed by SQLite (stdlib only).

Each chunk is one row: its document, title, text, and embedding stored
as a float array blob. Search loads the rows and ranks by cosine
similarity in Python. That is deliberately simple: it works with no
Docker, no PostgreSQL, and no external service, which is what Phase 2
needs on a laptop and in CI.

Production option, documented in docker-compose.yml: PostgreSQL +
pgvector, same chunk/embedding shape, one database for records and
vectors. The store API (add / search / counts) is the seam where that
swap happens — the agent and the API do not know which store is used.
"""

from __future__ import annotations

import array
import json
import sqlite3
from pathlib import Path

from app.rag.embeddings import cosine_similarity

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    title TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
"""


class VectorStore:
    """SQLite-backed chunk store with cosine-similarity search."""

    store_type = "sqlite"

    def __init__(self, path: str = "data/vector_store.db") -> None:
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False: FastAPI runs endpoints in a thread pool.
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def add_chunks(
        self, doc_id: str, title: str, chunks: list[str], embeddings: list[list[float]]
    ) -> int:
        """Store chunks, replacing any previous chunks for this document."""
        self._conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
        for index, (text, vector) in enumerate(zip(chunks, embeddings)):
            blob = array.array("f", vector).tobytes()
            self._conn.execute(
                "INSERT INTO chunks (id, doc_id, title, chunk_index, text, embedding)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (f"{doc_id}#{index}", doc_id, title, index, text, blob),
            )
        self._conn.commit()
        return len(chunks)

    def search(self, query_vector: list[float], top_k: int = 4) -> list[dict]:
        """Return the top-k chunks by cosine similarity, best first."""
        rows = self._conn.execute(
            "SELECT id, doc_id, title, chunk_index, text, embedding FROM chunks"
        ).fetchall()
        scored: list[tuple[float, dict]] = []
        for chunk_id, doc_id, title, index, text, blob in rows:
            vector = list(array.array("f", blob))
            score = cosine_similarity(query_vector, vector)
            scored.append(
                (
                    score,
                    {
                        "chunk_id": chunk_id,
                        "doc_id": doc_id,
                        "title": title,
                        "chunk_index": index,
                        "text": text,
                        "score": round(score, 4),
                    },
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:top_k]]

    def doc_count(self) -> int:
        row = self._conn.execute("SELECT COUNT(DISTINCT doc_id) FROM chunks").fetchone()
        return int(row[0]) if row else 0

    def chunk_count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM chunks").fetchone()
        return int(row[0]) if row else 0

    def list_docs(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT doc_id, title, COUNT(*) FROM chunks GROUP BY doc_id, title"
            " ORDER BY doc_id"
        ).fetchall()
        return [
            {"doc_id": doc_id, "title": title, "chunks": count}
            for doc_id, title, count in rows
        ]

    def to_json(self) -> str:
        return json.dumps({"docs": self.doc_count(), "chunks": self.chunk_count()})
