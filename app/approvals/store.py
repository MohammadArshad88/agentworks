"""Human approval gate: sensitive actions wait here until approved.

An approval request is created by the agent when it wants to run a
sensitive tool (send email, refund, delete). Nothing sensitive executes
while the request is pending. A human approves or rejects it through
the API; only an approval executes the action, and the outcome is
recorded on the request. Rejection executes nothing.
"""

from __future__ import annotations

import itertools
import time

from app.tools.records import delete_record, refund_order, send_email

# Action name -> the function that executes it once approved.
_EXECUTORS = {
    "send_email": lambda payload: send_email(
        payload["customer_id"], payload["subject"], payload["body"]
    ),
    "refund_order": lambda payload: refund_order(payload["order_id"]),
    "delete_record": lambda payload: delete_record(payload["record_id"]),
}


class ApprovalStore:
    """In-memory approval requests."""

    def __init__(self) -> None:
        self._requests: dict[str, dict] = {}
        self._counter = itertools.count(1)

    def create(
        self, action: str, payload: dict, session_id: str = "", question: str = ""
    ) -> dict:
        approval_id = f"APR-{next(self._counter):04d}"
        request = {
            "approval_id": approval_id,
            "action": action,
            "payload": payload,
            "session_id": session_id,
            "question": question,
            "status": "pending",
            "result": None,
            "created_at": time.time(),
            "decided_at": None,
        }
        self._requests[approval_id] = request
        return dict(request)

    def get(self, approval_id: str) -> dict | None:
        request = self._requests.get(approval_id)
        return dict(request) if request else None

    def list_pending(self) -> list[dict]:
        return [
            dict(request)
            for request in self._requests.values()
            if request["status"] == "pending"
        ]

    def counts(self) -> dict:
        """Approval totals by status (used by GET /metrics)."""
        totals = {"pending": 0, "approved": 0, "rejected": 0}
        for request in self._requests.values():
            totals[request["status"]] = totals.get(request["status"], 0) + 1
        totals["total"] = sum(totals.values())
        return totals

    def decide(self, approval_id: str, approve: bool) -> dict | None:
        """Approve (execute) or reject (do nothing). Returns the request."""
        request = self._requests.get(approval_id)
        if request is None or request["status"] != "pending":
            return dict(request) if request else None
        if not approve:
            request["status"] = "rejected"
            request["decided_at"] = time.time()
            return dict(request)
        executor = _EXECUTORS.get(request["action"])
        if executor is None:
            request["status"] = "rejected"
            request["result"] = {"error": f"unknown action: {request['action']}"}
            request["decided_at"] = time.time()
            return dict(request)
        try:
            request["result"] = executor(request["payload"])
            request["status"] = "approved"
        except Exception as exc:  # noqa: BLE001 - surface the tool error
            request["status"] = "rejected"
            request["result"] = {"error": str(exc)}
        request["decided_at"] = time.time()
        return dict(request)

    def clear(self) -> None:
        self._requests.clear()
        self._counter = itertools.count(1)
