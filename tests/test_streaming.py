"""Phase 4 streaming tests: POST /ask/stream (Server-Sent Events)."""

import json

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

RETURNS_TEXT = (
    "Opened electronics can be returned within 30 days of delivery "
    "for a full refund. A refund for a duplicate charge is issued in full."
)


def _ingest_returns():
    client.post(
        "/ingest",
        json={"doc_id": "returns", "title": "Returns Policy", "text": RETURNS_TEXT},
    )


def _read_stream(response):
    """Parse an SSE response into (chunks, done_event)."""
    chunks = []
    done = None
    for line in response.text.splitlines():
        if not line.startswith("data: "):
            continue
        event = json.loads(line[len("data: "):])
        if event["type"] == "chunk":
            chunks.append(event["text"])
        elif event["type"] == "done":
            done = event
    return chunks, done


def test_stream_returns_answer_in_chunks_then_done():
    _ingest_returns()
    response = client.post(
        "/ask/stream",
        json={"question": "What is the return window for opened electronics?",
              "session_id": "stream-1"},
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    chunks, done = _read_stream(response)
    assert chunks, "stream sent no chunks"
    assert "30 days" in "".join(chunks)
    assert done is not None
    assert done["status"] == "done"
    assert done["sources"][0]["title"] == "Returns Policy"
    assert done["session_id"] == "stream-1"


def test_stream_refund_still_pauses_for_approval():
    _ingest_returns()
    response = client.post(
        "/ask/stream",
        json={"question": "Refund order ORD-1001 for Ava Patel",
              "session_id": "stream-2"},
    )
    assert response.status_code == 200
    chunks, done = _read_stream(response)
    assert "".join(chunks)
    assert done is not None
    assert done["status"] == "awaiting_approval"
    assert done["pending_approval_id"]


def test_stream_records_session_like_ask():
    _ingest_returns()
    client.post(
        "/ask/stream",
        json={"question": "What is the return window?", "session_id": "stream-3"},
    )
    history = client.get("/sessions/stream-3").json()["history"]
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"


def test_ask_still_works_unchanged():
    _ingest_returns()
    response = client.post(
        "/ask",
        json={"question": "What is the return window for opened electronics?",
              "session_id": "stream-4"},
    )
    assert response.status_code == 200
    assert "30 days" in response.json()["answer"]
