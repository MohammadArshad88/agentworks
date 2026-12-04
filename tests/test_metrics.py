"""Phase 3 metrics tests: /metrics + /stats, per-request log."""

from fastapi.testclient import TestClient

from app.core.metrics import MetricsStore
from app.main import app

client = TestClient(app)


def test_metrics_records_ask_request():
    client.post(
        "/ingest",
        json={"doc_id": "returns", "title": "Returns Policy",
              "text": "Opened electronics can be returned within 30 days of delivery "
              "for a full refund. A refund for a duplicate charge is issued in full."},
    )
    client.post(
        "/ask",
        json={"question": "What is the return window for opened electronics?",
              "session_id": "metrics-1"},
    )
    response = client.get("/metrics")
    assert response.status_code == 200
    body = response.json()
    assert body["requests"] == 1
    assert body["requests_by_endpoint"] == {"/ask": 1}
    assert body["avg_latency_ms"] > 0
    assert body["embedding_modes"] == {"hash": 1}
    assert body["llm_used_requests"] == 0
    assert body["approvals"] == {
        "pending": 0, "approved": 0, "rejected": 0, "total": 0,
    }
    recent = body["recent"]
    assert len(recent) == 1
    assert recent[0]["endpoint"] == "/ask"
    assert recent[0]["status"] == "done"
    assert recent[0]["question"] == "What is the return window for opened electronics?"
    assert recent[0]["retrieval_scores"]


def test_metrics_counts_approvals():
    client.post(
        "/ask",
        json={"question": "Refund order ORD-1001 for Ava Patel",
              "session_id": "metrics-2"},
    )
    body = client.get("/metrics").json()
    assert body["approvals"]["pending"] == 1
    assert body["approvals"]["total"] == 1
    assert body["recent"][0]["status"] == "awaiting_approval"


def test_stats_alias_matches_metrics():
    client.post("/ask", json={"question": "Hello?", "session_id": "metrics-3"})
    assert client.get("/stats").json() == client.get("/metrics").json()


def test_metrics_store_summary_and_recent():
    store = MetricsStore(":memory:")
    store.record("/ask", "q1", 120.5, False, "hash", [0.9, 0.5], ["lookup_order"], "done")
    store.record("/ask", "q2", 80.0, True, "ollama", [0.8], [], "done")
    summary = store.summary()
    assert summary["requests"] == 2
    assert summary["avg_latency_ms"] == 100.25
    assert summary["llm_used_requests"] == 1
    assert summary["embedding_modes"] == {"hash": 1, "ollama": 1}
    recent = store.recent(limit=1)
    assert len(recent) == 1
    assert recent[0]["question"] == "q2"
    assert recent[0]["tool_calls"] == []
