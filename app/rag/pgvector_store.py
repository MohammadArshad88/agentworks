"""PostgreSQL + pgvector vector store (Phase 3, production option).

Same interface as the SQLite store in ``app/rag/store.py`` — ``add_chunks``,
``search``, ``doc_count``, ``chunk_count``, ``list_docs`` — so the agent
and the API never know which store is behind them. It is only used when
``DATABASE_URL`` is set (see ``app/state.py``); otherwise the SQLite
store stays the default, and a failed Postgres connection falls back
to SQLite with a warning instead of stopping the API.

Schema: one ``chunks`` table, one row per chunk, embedding stored as a
``vector(dim)`` column and ranked with pgvector's cosine distance
operator (``<=>``). ``dim`` must match the embedder's output dimension:
384 for the local hash embedding, 768 for ``nomic-embed-text`` via
Ollama — set ``EMBEDDING_DIM`` to match (see ``.env.example``).

``psycopg`` is an optional dependency: importing this module without
it installed raises a clear error telling the reader to install it.
"""

from __future__ import annotations

import json


def _vector_literal(vector: list[float]) -> str:
    """Render an embedding as a pgvector text literal, e.g. ``[0.1,0.2]``.

    Plain psycopg has no pgvector binary adapter, so vectors are passed
    as text and cast with ``::vector`` in the SQL.
    """
    return "[" + ",".join(repr(float(v)) for v in vector) + "]"


_SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    title TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding vector({dim}) NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding
    ON chunks USING hnsw (embedding vector_cosine_ops);
"""


class PgVectorStore:
    """PostgreSQL + pgvector chunk store with cosine-distance search."""

    store_type = "pgvector"

    def __init__(self, database_url: str, dim: int = 384) -> None:
        try:
            import psycopg
        except ImportError as exc:  # pragma: no cover - missing optional dep
            raise RuntimeError(
                "psycopg is required for the pgvector store: "
                "pip install 'psycopg[binary]>=3.2'"
            ) from exc
        self.database_url = database_url
        self.dim = dim
        self._conn = psycopg.connect(database_url, autocommit=True)
        with self._conn.cursor() as cur:
            cur.execute(_SCHEMA.format(dim=int(dim)))

    def add_chunks(
        self, doc_id: str, title: str, chunks: list[str], embeddings: list[list[float]]
    ) -> int:
        """Store chunks, replacing any previous chunks for this document."""
        with self._conn.cursor() as cur:
            cur.execute("DELETE FROM chunks WHERE doc_id = %s", (doc_id,))
            for index, (text, vector) in enumerate(zip(chunks, embeddings)):
                cur.execute(
                    "INSERT INTO chunks (id, doc_id, title, chunk_index, text,"
                    " embedding) VALUES (%s, %s, %s, %s, %s, %s::vector)",
                    (
                        f"{doc_id}#{index}",
                        doc_id,
                        title,
                        index,
                        text,
                        _vector_literal(vector),
                    ),
                )
        return len(chunks)

    def search(self, query_vector: list[float], top_k: int = 4) -> list[dict]:
        """Return the top-k chunks by cosine similarity, best first."""
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT id, doc_id, title, chunk_index, text,"
                " 1 - (embedding <=> %s::vector) AS score"
                " FROM chunks ORDER BY embedding <=> %s::vector LIMIT %s",
                (
                    _vector_literal(query_vector),
                    _vector_literal(query_vector),
                    top_k,
                ),
            )
            rows = cur.fetchall()
        return [
            {
                "chunk_id": chunk_id,
                "doc_id": doc_id,
                "title": title,
                "chunk_index": index,
                "text": text,
                "score": round(float(score), 4),
            }
            for chunk_id, doc_id, title, index, text, score in rows
        ]

    def doc_count(self) -> int:
        with self._conn.cursor() as cur:
            cur.execute("SELECT COUNT(DISTINCT doc_id) FROM chunks")
            row = cur.fetchone()
        return int(row[0]) if row else 0

    def chunk_count(self) -> int:
        with self._conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM chunks")
            row = cur.fetchone()
        return int(row[0]) if row else 0

    def list_docs(self) -> list[dict]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT doc_id, title, COUNT(*) FROM chunks GROUP BY doc_id, title"
                " ORDER BY doc_id"
            )
            rows = cur.fetchall()
        return [
            {"doc_id": doc_id, "title": title, "chunks": count}
            for doc_id, title, count in rows
        ]

    def to_json(self) -> str:
        return json.dumps({"docs": self.doc_count(), "chunks": self.chunk_count()})

    def close(self) -> None:
        self._conn.close()
