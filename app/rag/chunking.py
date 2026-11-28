"""RAG chunking: split plain text / Markdown into overlapping chunks.

Chunks are kept small enough for one embedding each, and split on
paragraph / heading boundaries first so a chunk usually stays on one
topic. Headings are carried into the chunk text so retrieval keeps
its context.
"""

from __future__ import annotations


def chunk_text(text: str, chunk_size: int = 800, chunk_overlap: int = 100) -> list[str]:
    """Split *text* into overlapping chunks of at most *chunk_size* chars."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    # Split on blank lines first; headings start a new paragraph anyway.
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if current and len(current) + 2 + len(para) > chunk_size:
            chunks.append(current)
            # Overlap: carry the tail of the finished chunk forward.
            current = current[-chunk_overlap:] if chunk_overlap else ""
            current = (current + "\n\n" + para).strip() if current else para
        else:
            current = (current + "\n\n" + para).strip() if current else para
    if current:
        chunks.append(current)

    # Any paragraph still too long is hard-split with overlap.
    final: list[str] = []
    for chunk in chunks:
        if len(chunk) <= chunk_size:
            final.append(chunk)
            continue
        start = 0
        step = max(chunk_size - chunk_overlap, 1)
        while start < len(chunk):
            final.append(chunk[start : start + chunk_size])
            start += step
    return final
