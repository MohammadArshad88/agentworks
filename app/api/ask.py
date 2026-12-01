"""Ask / chat endpoints: run a question through the LangGraph agent.

Each run is timed and recorded in the local metrics log (latency,
LLM use, embedding mode, retrieval scores, tool calls) — see
app/core/metrics.py and GET /metrics.
"""

from __future__ import annotations

import time
import uuid

from fastapi import APIRouter
from pydantic import BaseModel

from app import state as app_state
from app.agent.graph import run_agent

router = APIRouter()


class AskRequest(BaseModel):
    question: str
    session_id: str | None = None


def _run_and_log(payload: AskRequest, endpoint: str) -> dict:
    session_id = payload.session_id or f"session-{uuid.uuid4().hex[:8]}"
    started = time.perf_counter()
    result = run_agent(payload.question, session_id=session_id)
    latency_ms = (time.perf_counter() - started) * 1000.0
    app_state.get_metrics_store().record(
        endpoint=endpoint,
        question=payload.question,
        latency_ms=latency_ms,
        llm_used=bool(result.get("llm_used")),
        embedding_mode=app_state.get_embedder().active_mode,
        retrieval_scores=[s.get("score", 0.0) for s in result.get("sources", [])],
        tool_calls=[c.get("tool", "") for c in result.get("tool_calls", [])],
        status=str(result.get("status", "")),
    )
    return result


@router.post("/ask")
def ask(payload: AskRequest) -> dict:
    """Ask the agent a question. Returns the answer + source citations."""
    return _run_and_log(payload, endpoint="/ask")


@router.post("/chat")
def chat(payload: AskRequest) -> dict:
    """Alias for /ask — same agent run, same response shape."""
    return _run_and_log(payload, endpoint="/chat")


@router.get("/sessions")
def list_sessions() -> dict:
    """Session ids that have conversation history."""
    sessions = app_state.get_session_store()
    return {"sessions": sessions.list_sessions(), "backend": sessions.backend}


@router.get("/sessions/{session_id}")
def get_session(session_id: str) -> dict:
    """Conversation history for one session."""
    sessions = app_state.get_session_store()
    return {"session_id": session_id, "history": sessions.get_history(session_id)}
