"""RAG package: chunking, embeddings, local vector store, ingestion, LLM."""

from app.rag.chunking import chunk_text
from app.rag.embeddings import Embedder, cosine_similarity
from app.rag.ingest import ingest_directory, ingest_text
from app.rag.llm import ollama_chat, ollama_reachable
from app.rag.store import VectorStore

__all__ = [
    "Embedder",
    "VectorStore",
    "chunk_text",
    "cosine_similarity",
    "ingest_directory",
    "ingest_text",
    "ollama_chat",
    "ollama_reachable",
]
