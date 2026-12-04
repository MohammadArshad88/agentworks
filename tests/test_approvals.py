"""Phase 2 approval-gate tests: sensitive actions wait, then run once."""

from fastapi.testclient import TestClient

from app.main import app
from app.tools.records import ORDERS, SENT_EMAILS

client = TestClient(app)


def test_send_email_blocked_without_approval():
    response = client.post(
        "/ask",
        json={"question": "Send an email to Ava Patel about her order ORD-1001"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "awaiting_approval"
    assert body["pending_approval_id"] is not None
    # Nothing was sent.
    assert SENT_EMAILS == []

    approval_id = body["pending_approval_id"]
    pending = client.get("/approvals")
    assert any(item["approval_id"] == approval_id for item in pending.json()["pending"])


def test_send_email_runs_after_approval():
    ask = client.post(
        "/ask",
        json={"question": "Send an email to Ava Patel about her order ORD-1001"},
    )
    approval_id = ask.json()["pending_approval_id"]

    approved = client.post(f"/approvals/{approval_id}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["result"]["status"] == "sent"
    assert len(SENT_EMAILS) == 1
    assert SENT_EMAILS[0]["to"] == "ava@example.com"

    # Deciding the same approval twice is rejected.
    again = client.post(f"/approvals/{approval_id}/approve")
    assert again.status_code == 409


def test_refund_rejected_executes_nothing():
    ask = client.post(
        "/ask", json={"question": "Refund order ORD-1002 for Liam Chen"}
    )
    approval_id = ask.json()["pending_approval_id"]
    assert ask.json()["status"] == "awaiting_approval"

    rejected = client.post(f"/approvals/{approval_id}/reject")
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    order = next(o for o in ORDERS if o["order_id"] == "ORD-1002")
    assert order["status"] == "shipped"


def test_refund_approved_executes_refund():
    ask = client.post(
        "/ask", json={"question": "Refund order ORD-1002 for Liam Chen"}
    )
    approval_id = ask.json()["pending_approval_id"]
    approved = client.post(f"/approvals/{approval_id}/approve")
    assert approved.status_code == 200
    assert approved.json()["result"]["status"] == "refunded"
    order = next(o for o in ORDERS if o["order_id"] == "ORD-1002")
    assert order["status"] == "refunded"


def test_unknown_approval_is_404():
    assert client.get("/approvals/APR-9999").status_code == 404
    assert client.post("/approvals/APR-9999/approve").status_code == 404
