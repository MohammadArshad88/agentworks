"""Document ingestion: read Markdown / text files, chunk, embed, store."""

from __future__ import annotations

from pathlib import Path

from app.rag.chunking import chunk_text
from app.rag.embeddings import Embedder
from app.rag.store import VectorStore


def ingest_text(
    store: VectorStore,
    embedder: Embedder,
    doc_id: str,
    title: str,
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> dict:
    """Chunk + embed one document and store it. Returns counts."""
    chunks = chunk_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    embeddings = embedder.embed_many(chunks)
    stored = store.add_chunks(doc_id, title, chunks, embeddings)
    return {"doc_id": doc_id, "title": title, "chunks": stored}


def ingest_directory(
    store: VectorStore,
    embedder: Embedder,
    directory: str,
    chunk_size: int = 800,
    chunk_overlap: int = 100,
) -> list[dict]:
    """Ingest every .md / .txt file in *directory* (non-recursive)."""
    results: list[dict] = []
    docs_dir = Path(directory)
    if not docs_dir.is_dir():
        return results
    for path in sorted(docs_dir.iterdir()):
        if path.suffix.lower() not in {".md", ".txt"} or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        title = _title_from_text(path.stem, text)
        results.append(
            ingest_text(
                store,
                embedder,
                doc_id=path.stem,
                title=title,
                text=text,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
        )
    return results


def _title_from_text(stem: str, text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
    return stem.replace("-", " ").replace("_", " ").title()
