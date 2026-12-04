"""Ask / chat endpoints: run a question through the LangGraph agent.

Each run is timed and recorded in the local metrics log (latency,
LLM use, embedding mode, retrieval scores, tool calls) — see
app/core/metrics.py and GET /metrics.

Phase 4 adds POST /ask/stream (Server-Sent Events). The agent run
itself is unchanged — it composes the full answer first (the Ollama
client in app/rag/llm.py is non-streaming), and the endpoint then
sends that answer to the browser in word-sized chunks, followed by
one final event carrying the sources, tool calls, status and any
pending approval. So the UI shows the answer word-by-word, but this
is not live LLM token streaming yet: the first chunk only arrives
after the agent has finished. If streaming fails, the UI falls back
to the plain POST /ask response.

Phase 4 also numbers things like order numbers, using the same
sequential-counter pattern as the approval gate (APR-0001 in
app/approvals/store.py). A new chat with no session id gets
CHAT-0001, CHAT-0002, ... and every /ask, /chat and /ask/stream
request gets REQ-0001, REQ-0002, ... in its response. A client that
sends an old-style session id (for example ``session-a1b2c3d4``)
still gets it back unchanged — only newly created ids use the new
format. The counters are in-memory only: they restart from 0001
when the server restarts, and they are not shared between two
running servers.
"""

from __future__ import annotations

import itertools
import json
import re
import time

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app import state as app_state
from app.agent.graph import run_agent

router = APIRouter()

# Sequential, human-readable numbers (in-memory; see the module
# docstring). Same pattern as the approval gate's APR-0001.
_chat_counter = itertools.count(1)
_request_counter = itertools.count(1)


def reset_counters() -> None:
    """Restart the CHAT-/REQ- counters from 0001 (used by tests)."""
    global _chat_counter, _request_counter
    _chat_counter = itertools.count(1)
    _request_counter = itertools.count(1)


def _new_session_id() -> str:
    return f"CHAT-{next(_chat_counter):04d}"


def _new_request_id() -> str:
    return f"REQ-{next(_request_counter):04d}"


class AskRequest(BaseModel):
    question: str
    session_id: str | None = None


def _run_and_log(payload: AskRequest, endpoint: str) -> dict:
    # A session id sent by the client is kept as-is (backwards
    # compatibility with old random ids); only a missing one is
    # minted as CHAT-0001, CHAT-0002, ...
    session_id = payload.session_id or _new_session_id()
    started = time.perf_counter()
    result = run_agent(payload.question, session_id=session_id)
    result["request_id"] = _new_request_id()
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


def _word_chunks(answer: str):
    """Split an answer into word-sized chunks, keeping the spaces."""
    for match in re.finditer(r"\S+\s*", answer):
        yield match.group(0)


def _sse_event(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


@router.post("/ask")
def ask(payload: AskRequest) -> dict:
    """Ask the agent a question. Returns the answer + source citations."""
    return _run_and_log(payload, endpoint="/ask")


@router.post("/ask/stream")
def ask_stream(payload: AskRequest) -> StreamingResponse:
    """Ask the agent and receive the answer as Server-Sent Events.

    Events, in order:
    - {"type": "chunk", "text": "..."} — one word-sized piece of the
      answer, sent as soon as the agent run has finished.
    - {"type": "done", "status": ..., "sources": [...],
       "tool_calls": [...], "pending_approval_id": ...,
       "llm_used": ..., "session_id": ..., "request_id": ...} — the
      final event, with everything POST /ask returns except the
      answer text itself.
    """
    result = _run_and_log(payload, endpoint="/ask/stream")

    def generate():
        for chunk in _word_chunks(str(result.get("answer", ""))):
            yield _sse_event({"type": "chunk", "text": chunk})
        yield _sse_event(
            {
                "type": "done",
                "status": result.get("status", ""),
                "sources": result.get("sources", []),
                "tool_calls": result.get("tool_calls", []),
                "pending_approval_id": result.get("pending_approval_id"),
                "llm_used": result.get("llm_used", False),
                "session_id": result.get("session_id"),
                "request_id": result.get("request_id"),
            }
        )

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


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
