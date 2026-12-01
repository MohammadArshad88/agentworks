"""Shared runtime state: the singletons the API, agent and tests use.

One place owns the RAG store, embedder, session store, approval store
and metrics store, so the API and the agent always see the same data.
``reset_state`` rebuilds them — tests use it with an in-memory vector
store so they never touch the on-disk database.

Vector store selection (Phase 3): SQLite is the default. When
``DATABASE_URL`` is set, the PostgreSQL + pgvector store is tried
instead; if Postgres cannot be reached (or psycopg is not installed),
startup falls back to SQLite with a warning and the API still runs —
Postgres is an option, never a requirement.
"""

from __future__ import annotations

import logging

from app.approvals.store import ApprovalStore
from app.core.config import settings
from app.core.metrics import MetricsStore
from app.memory.sessions import SessionStore
from app.rag.embeddings import Embedder
from app.rag.store import VectorStore

logger = logging.getLogger("agentworks.state")

rag_store: VectorStore | None = None
embedder: Embedder | None = None
session_store: SessionStore | None = None
approval_store: ApprovalStore | None = None
metrics_store: MetricsStore | None = None


def create_vector_store(
    database_url: str = "", vector_store_path: str = "", dim: int = 384
) -> VectorStore:
    """Build the vector store: pgvector when DATABASE_URL is set, else SQLite.

    A DATABASE_URL that cannot be connected to falls back to SQLite
    with a warning — the API must still start on a laptop without
    Postgres running.
    """
    if database_url:
        try:
            from app.rag.pgvector_store import PgVectorStore

            store = PgVectorStore(database_url, dim=dim)
            logger.info("Vector store: pgvector (%s)", database_url.split("@")[-1])
            return store
        except Exception as exc:  # noqa: BLE001 - fall back, never fail startup
            logger.warning(
                "pgvector store unavailable (%s); falling back to SQLite", exc
            )
    return VectorStore(vector_store_path or settings.vector_store_path)


def get_rag_store() -> VectorStore:
    global rag_store
    if rag_store is None:
        rag_store = create_vector_store(
            database_url=settings.database_url,
            vector_store_path=settings.vector_store_path,
            dim=settings.embedding_dim,
        )
    return rag_store


def get_embedder() -> Embedder:
    global embedder
    if embedder is None:
        embedder = Embedder(
            mode=settings.embedding_mode,
            base_url=settings.ollama_base_url,
            model=settings.ollama_embedding_model,
            dim=settings.embedding_dim,
        )
    return embedder


def get_session_store() -> SessionStore:
    global session_store
    if session_store is None:
        session_store = SessionStore(settings.redis_url)
    return session_store


def get_approval_store() -> ApprovalStore:
    global approval_store
    if approval_store is None:
        approval_store = ApprovalStore()
    return approval_store


def get_metrics_store() -> MetricsStore:
    global metrics_store
    if metrics_store is None:
        metrics_store = MetricsStore(settings.metrics_db_path)
    return metrics_store


def reset_state(vector_store_path: str | None = None) -> None:
    """Rebuild all stores. Tests pass ``:memory:`` for an isolated store."""
    global rag_store, embedder, session_store, approval_store, metrics_store
    rag_store = VectorStore(vector_store_path or settings.vector_store_path)
    embedder = Embedder(
        mode=settings.embedding_mode,
        base_url=settings.ollama_base_url,
        model=settings.ollama_embedding_model,
        dim=settings.embedding_dim,
    )
    session_store = SessionStore("")
    approval_store = ApprovalStore()
    metrics_store = MetricsStore(":memory:")
