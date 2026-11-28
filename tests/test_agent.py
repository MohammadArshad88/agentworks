"""Phase 2 agent tests: happy path, tools, session memory."""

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


def test_agent_happy_path_knowledge_question():
    _ingest_returns()
    response = client.post(
        "/ask",
        json={"question": "What is the return window for opened electronics?",
              "session_id": "test-1"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    assert body["plan"] == ["retrieve"]
    assert "30 days" in body["answer"]
    assert body["sources"][0]["title"] == "Returns Policy"


def test_agent_looks_up_order_and_creates_ticket():
    _ingest_returns()
    response = client.post(
        "/ask",
        json={
            "question": "Customer Ava Patel was charged twice for order ORD-1001, "
            "open a ticket for this",
            "session_id": "test-2",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    tools = {call["tool"] for call in body["tool_calls"]}
    assert "lookup_order" in tools
    assert "create_ticket" in tools
    ticket = next(
        call["result"] for call in body["tool_calls"] if call["tool"] == "create_ticket"
    )
    assert ticket["status"] == "open"
    assert ticket["ticket_id"].startswith("TKT-")


def test_session_history_is_recorded():
    _ingest_returns()
    client.post(
        "/ask",
        json={"question": "What is the return window?", "session_id": "test-3"},
    )
    response = client.get("/sessions/test-3")
    assert response.status_code == 200
    history = response.json()["history"]
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"

    sessions = client.get("/sessions")
    assert "test-3" in sessions.json()["sessions"]


def test_chat_alias_matches_ask():
    _ingest_returns()
    response = client.post(
        "/chat", json={"question": "What is the return window for opened electronics?"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "done"
