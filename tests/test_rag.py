"""Phase 2 RAG tests: chunking, ingestion, retrieval with citations."""

from fastapi.testclient import TestClient

from app.main import app
from app.rag.chunking import chunk_text

client = TestClient(app)

SAMPLE_TEXT = (
    "Opened electronics can be returned within 30 days of delivery "
    "for a full refund. Unopened items can be returned within 60 days."
)


def test_chunk_text_splits_long_text():
    long_text = "word " * 500  # ~2500 chars, one paragraph
    chunks = chunk_text(long_text, chunk_size=800, chunk_overlap=100)
    assert len(chunks) >= 3
    assert all(len(c) <= 800 for c in chunks)
    assert chunks[0].startswith("word")


def test_chunk_text_short_text_is_one_chunk():
    assert chunk_text("hello world") == ["hello world"]
    assert chunk_text("") == []


def test_ingest_and_status():
    response = client.post(
        "/ingest",
        json={"doc_id": "returns", "title": "Returns Policy", "text": SAMPLE_TEXT},
    )
    assert response.status_code == 200
    assert response.json()["chunks"] == 1

    status = client.get("/ingest/status")
    assert status.status_code == 200
    assert status.json()["docs"] == 1
    assert status.json()["chunks"] == 1


def test_ingest_sample_documents():
    response = client.post("/ingest/sample")
    assert response.status_code == 200
    body = response.json()
    assert body["total_docs"] == 3
    assert body["total_chunks"] >= 3
    titles = {doc["title"] for doc in body["documents"]}
    assert "Returns and Refunds Policy" in titles


def test_ask_returns_citation_for_ingested_doc():
    client.post(
        "/ingest",
        json={"doc_id": "returns", "title": "Returns Policy", "text": SAMPLE_TEXT},
    )
    response = client.post(
        "/ask", json={"question": "What is the return window for opened electronics?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    assert body["sources"], "expected a citation for the ingested doc"
    assert body["sources"][0]["doc_id"] == "returns"
    assert "30 days" in body["answer"]


def test_ask_with_no_relevant_doc_says_so():
    client.post(
        "/ingest",
        json={"doc_id": "returns", "title": "Returns Policy", "text": SAMPLE_TEXT},
    )
    response = client.post(
        "/ask", json={"question": "What is the capital city of France?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    assert body["sources"] == []
    assert "couldn't find" in body["answer"]
