"""Ingestion endpoints: add documents to the RAG store."""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from pydantic import BaseModel

from app import state as app_state
from app.core.config import settings
from app.rag.ingest import ingest_directory, ingest_text
from app.rag.llm import ollama_reachable

router = APIRouter()


class IngestRequest(BaseModel):
    doc_id: str | None = None
    title: str | None = None
    text: str


@router.post("/ingest")
def ingest_document(payload: IngestRequest) -> dict:
    """Ingest one document (plain text / Markdown) into the RAG store."""
    store = app_state.get_rag_store()
    embedder = app_state.get_embedder()
    doc_id = payload.doc_id or f"doc-{uuid.uuid4().hex[:8]}"
    result = ingest_text(
        store,
        embedder,
        doc_id=doc_id,
        title=payload.title or doc_id,
        text=payload.text,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    result["embedding_mode"] = embedder.active_mode
    return result


@router.post("/ingest/sample")
def ingest_sample_documents() -> dict:
    """Ingest the sample company documents in data/docs/."""
    store = app_state.get_rag_store()
    embedder = app_state.get_embedder()
    results = ingest_directory(
        store,
        embedder,
        settings.data_docs_dir,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    return {
        "documents": results,
        "total_docs": store.doc_count(),
        "total_chunks": store.chunk_count(),
        "embedding_mode": embedder.active_mode,
    }


@router.get("/ingest/status")
def ingest_status() -> dict:
    """How much is in the RAG store, and whether Ollama is reachable."""
    store = app_state.get_rag_store()
    embedder = app_state.get_embedder()
    return {
        "docs": store.doc_count(),
        "chunks": store.chunk_count(),
        "documents": store.list_docs(),
        "embedding_mode": embedder.active_mode,
        "ollama_reachable": ollama_reachable(settings.ollama_base_url),
        "ollama_model": settings.llm_model,
        "vector_store": settings.vector_store_path,
        "vector_store_type": getattr(store, "store_type", "sqlite"),
    }
