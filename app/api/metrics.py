"""Metrics endpoints: GET /metrics and GET /stats (same payload).

Summarises the local per-request log (see app/core/metrics.py):
request counts, average latency, how many runs used the LLM, which
embedding mode was active, approval totals, and the most recent
requests. Read-only; nothing here touches the LLM or the vector
store, so it answers even when they are down.
"""

from __future__ import annotations

from fastapi import APIRouter

from app import state as app_state

router = APIRouter()


def _metrics_payload() -> dict:
    metrics = app_state.get_metrics_store()
    approvals = app_state.get_approval_store()
    payload = metrics.summary()
    payload["approvals"] = approvals.counts()
    payload["recent"] = metrics.recent(limit=10)
    return payload


@router.get("/metrics")
def metrics() -> dict:
    """Request / latency / approval summary from the local metrics log."""
    return _metrics_payload()


@router.get("/stats")
def stats() -> dict:
    """Alias for /metrics."""
    return _metrics_payload()
