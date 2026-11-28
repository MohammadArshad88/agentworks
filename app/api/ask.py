"""Ask / chat endpoints: run a question through the LangGraph agent."""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from pydantic import BaseModel

from app import state as app_state
from app.agent.graph import run_agent

router = APIRouter()


class AskRequest(BaseModel):
    question: str
    session_id: str | None = None


@router.post("/ask")
def ask(payload: AskRequest) -> dict:
    """Ask the agent a question. Returns the answer + source citations."""
    session_id = payload.session_id or f"session-{uuid.uuid4().hex[:8]}"
    result = run_agent(payload.question, session_id=session_id)
    return result


@router.post("/chat")
def chat(payload: AskRequest) -> dict:
    """Alias for /ask — same agent run, same response shape."""
    return ask(payload)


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
