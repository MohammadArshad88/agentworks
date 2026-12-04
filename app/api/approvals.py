"""Approval endpoints: list, inspect, approve or reject a request.

Approving a request executes its sensitive action (send email, refund,
delete) exactly once. Rejecting it executes nothing. A request that is
no longer pending cannot be decided again.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app import state as app_state

router = APIRouter()


@router.get("/approvals")
def list_approvals() -> dict:
    """Approval requests still waiting for a human decision."""
    approvals = app_state.get_approval_store()
    return {"pending": approvals.list_pending()}


@router.get("/approvals/{approval_id}")
def get_approval(approval_id: str) -> dict:
    approvals = app_state.get_approval_store()
    request = approvals.get(approval_id)
    if request is None:
        raise HTTPException(status_code=404, detail="approval not found")
    return request


@router.post("/approvals/{approval_id}/approve")
def approve(approval_id: str) -> dict:
    approvals = app_state.get_approval_store()
    request = approvals.get(approval_id)
    if request is None:
        raise HTTPException(status_code=404, detail="approval not found")
    if request["status"] != "pending":
        raise HTTPException(
            status_code=409, detail=f"approval already {request['status']}"
        )
    return approvals.decide(approval_id, approve=True)


@router.post("/approvals/{approval_id}/reject")
def reject(approval_id: str) -> dict:
    approvals = app_state.get_approval_store()
    request = approvals.get(approval_id)
    if request is None:
        raise HTTPException(status_code=404, detail="approval not found")
    if request["status"] != "pending":
        raise HTTPException(
            status_code=409, detail=f"approval already {request['status']}"
        )
    return approvals.decide(approval_id, approve=False)
