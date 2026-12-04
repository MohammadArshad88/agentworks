"""Phase 4 numbering tests: CHAT-0001 / REQ-0001 sequential ids."""

import json
import re

from fastapi.testclient import TestClient

from app.api import ask as ask_router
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


def test_new_chat_gets_sequential_chat_and_request_numbers():
    ask_router.reset_counters()
    _ingest_returns()
    first = client.post(
        "/ask", json={"question": "What is the return window for opened electronics?"}
    ).json()
    assert first["session_id"] == "CHAT-0001"
    assert first["request_id"] == "REQ-0001"
    second = client.post(
        "/ask", json={"question": "What is the return window for opened electronics?"}
    ).json()
    assert second["session_id"] == "CHAT-0002"
    assert second["request_id"] == "REQ-0002"


def test_old_random_session_id_is_kept_unchanged():
    ask_router.reset_counters()
    _ingest_returns()
    body = client.post(
        "/ask",
        json={
            "question": "What is the return window for opened electronics?",
            "session_id": "session-a1b2c3d4",
        },
    ).json()
    assert body["session_id"] == "session-a1b2c3d4"
    # The request still gets a sequential number.
    assert re.fullmatch(r"REQ-\d{4}", body["request_id"])


def test_stream_done_event_carries_chat_and_request_numbers():
    ask_router.reset_counters()
    _ingest_returns()
    response = client.post(
        "/ask/stream",
        json={"question": "What is the return window for opened electronics?"},
    )
    assert response.status_code == 200
    done = None
    for line in response.text.splitlines():
        if line.startswith("data: "):
            event = json.loads(line[len("data: "):])
            if event["type"] == "done":
                done = event
    assert done is not None
    assert done["session_id"] == "CHAT-0001"
    assert done["request_id"] == "REQ-0001"
