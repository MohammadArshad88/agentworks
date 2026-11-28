"""Shared runtime state: the singletons the API, agent and tests use.

One place owns the RAG store, embedder, session store and approval
store, so the API and the agent always see the same data. ``reset_state``
rebuilds them — tests use it with an in-memory vector store so they
never touch the on-disk database.
"""

from __future__ import annotations

from app.approvals.store import ApprovalStore
from app.core.config import settings
from app.memory.sessions import SessionStore
from app.rag.embeddings import Embedder
from app.rag.store import VectorStore

rag_store: VectorStore | None = None
embedder: Embedder | None = None
session_store: SessionStore | None = None
approval_store: ApprovalStore | None = None


def get_rag_store() -> VectorStore:
    global rag_store
    if rag_store is None:
        rag_store = VectorStore(settings.vector_store_path)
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


def reset_state(vector_store_path: str | None = None) -> None:
    """Rebuild all stores. Tests pass ``:memory:`` for an isolated store."""
    global rag_store, embedder, session_store, approval_store
    rag_store = VectorStore(vector_store_path or settings.vector_store_path)
    embedder = Embedder(
        mode=settings.embedding_mode,
        base_url=settings.ollama_base_url,
        model=settings.ollama_embedding_model,
        dim=settings.embedding_dim,
    )
    session_store = SessionStore("")
    approval_store = ApprovalStore()
