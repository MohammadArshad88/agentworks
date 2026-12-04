"""LangGraph agent: planner → retrieval → executor → reviewer.

The graph is an explicit state machine, not a prompt chain:

* plan — decide what the request needs: retrieval only, a record
  lookup, a ticket, or a sensitive action.
* retrieve — search the RAG store for the most relevant passages.
* execute — run the non-sensitive tools the plan calls for. Sensitive
  actions are never run here: they create an approval request and the
  run pauses as ``awaiting_approval``.
* review — compose the answer from the retrieved passages and the
  tool results. With Ollama running it drafts the answer from those
  passages; without it, it quotes the passages directly. If nothing
  relevant was retrieved, it says so instead of inventing an answer.

Session memory is kept outside the graph (app/memory): every run's
question and answer are stored under its session id.
"""

from __future__ import annotations

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app import state as app_state
from app.core.config import settings
from app.rag.llm import ollama_chat
from app.tools.records import (
    CUSTOMERS,
    create_ticket,
    draft_email,
    lookup_customer_by_name,
    lookup_order,
)

_ORDER_RE = re.compile(r"ORD-\d+", re.IGNORECASE)
_CUSTOMER_RE = re.compile(r"CUST-\d+", re.IGNORECASE)


class AgentState(TypedDict, total=False):
    question: str
    session_id: str
    plan: list[str]
    sources: list[dict]
    tool_calls: list[dict]
    pending_approval_id: str | None
    answer: str
    status: str
    llm_used: bool


def _find_customer(question: str) -> dict | None:
    match = _CUSTOMER_RE.search(question)
    if match:
        from app.tools.records import lookup_customer

        return lookup_customer(match.group(0).upper())
    for customer in CUSTOMERS:
        if customer["name"].lower() in question.lower():
            return lookup_customer_by_name(customer["name"])
    return None


def _find_order(question: str) -> dict | None:
    match = _ORDER_RE.search(question)
    if match:
        return lookup_order(match.group(0).upper())
    return None


def plan_node(state: AgentState) -> AgentState:
    """Decide the steps for this request."""
    question = state["question"].lower()
    steps = ["retrieve"]
    if "ticket" in question or "open a" in question:
        steps.append("create_ticket")
    if "order" in question or "charged" in question or "customer" in question:
        steps.append("lookup_record")
    if "send" in question and "email" in question:
        steps.append("send_email")
    if "refund" in question:
        steps.append("refund_order")
    if "delete" in question:
        steps.append("delete_record")
    return {**state, "plan": steps, "status": "planned"}


def retrieve_node(state: AgentState) -> AgentState:
    """Search the RAG store for passages relevant to the question."""
    store = app_state.get_rag_store()
    embedder = app_state.get_embedder()
    vector = embedder.embed(state["question"])
    sources = store.search(vector, top_k=settings.top_k)
    # Hash embeddings score on word overlap; drop near-zero matches so
    # an unrelated question does not cite a random passage.
    sources = [s for s in sources if s["score"] > 0.05]
    return {**state, "sources": sources, "status": "retrieved"}


def execute_node(state: AgentState) -> AgentState:
    """Run the plan's non-sensitive tools; pause sensitive ones."""
    question = state["question"]
    lower = question.lower()
    tool_calls: list[dict] = []
    pending: str | None = None

    customer = _find_customer(question)
    order = _find_order(question)

    if "lookup_record" in state.get("plan", []):
        if order is not None:
            tool_calls.append(
                {"tool": "lookup_order", "args": {"order_id": order["order_id"]},
                 "result": order}
            )
        elif customer is not None:
            tool_calls.append(
                {"tool": "lookup_customer",
                 "args": {"customer_id": customer["customer_id"]},
                 "result": customer}
            )

    if "create_ticket" in state.get("plan", []):
        owner = customer["customer_id"] if customer else "CUST-101"
        ticket = create_ticket(owner, state["question"][:120], priority="high"
                               if "priority" in lower or "charged" in lower
                               else "normal")
        tool_calls.append(
            {"tool": "create_ticket",
             "args": {"customer_id": owner, "subject": ticket["subject"]},
             "result": ticket}
        )

    # Sensitive actions: create the approval request, do not execute.
    approvals = app_state.get_approval_store()
    if "send_email" in state.get("plan", []):
        owner = customer["customer_id"] if customer else "CUST-101"
        draft = draft_email(owner, "Follow-up on your request", state["question"])
        tool_calls.append({"tool": "draft_email", "args": draft, "result": draft})
        request = approvals.create(
            action="send_email",
            payload={"customer_id": owner, "subject": draft["subject"],
                     "body": state["question"]},
            session_id=state.get("session_id", ""),
            question=state["question"],
        )
        pending = request["approval_id"]
    elif "refund_order" in state.get("plan", []):
        target = order["order_id"] if order else "ORD-1001"
        request = approvals.create(
            action="refund_order",
            payload={"order_id": target},
            session_id=state.get("session_id", ""),
            question=state["question"],
        )
        pending = request["approval_id"]
    elif "delete_record" in state.get("plan", []):
        request = approvals.create(
            action="delete_record",
            payload={"record_id": state["question"]},
            session_id=state.get("session_id", ""),
            question=state["question"],
        )
        pending = request["approval_id"]

    return {
        **state,
        "tool_calls": tool_calls,
        "pending_approval_id": pending,
        "status": "awaiting_approval" if pending else "executed",
    }


def _extractive_answer(state: AgentState) -> str:
    """Answer quoted from the retrieved passages and tool results."""
    parts: list[str] = []
    for call in state.get("tool_calls", []):
        result = call.get("result") or {}
        if call["tool"] == "lookup_order":
            parts.append(
                f"Order {result.get('order_id')} ({result.get('item')}) is "
                f"{result.get('status')}, amount ${result.get('amount')}."
            )
        elif call["tool"] == "lookup_customer":
            parts.append(
                f"Customer {result.get('name')} ({result.get('customer_id')}) "
                f"is on the {result.get('plan')} plan."
            )
        elif call["tool"] == "create_ticket":
            parts.append(
                f"Ticket {result.get('ticket_id')} was created "
                f"({result.get('status')}, {result.get('priority')} priority)."
            )
        elif call["tool"] == "draft_email":
            parts.append(f"An email draft was prepared for {result.get('to')}.")
    if state.get("sources"):
        parts.append("From the company documents:")
        for source in state["sources"]:
            snippet = " ".join(source["text"].split())[:300]
            parts.append(f"- {source['title']}: {snippet}")
    if not parts:
        return (
            "I couldn't find anything relevant in the company documents for "
            "that question, so I won't guess. Try rephrasing it, or ingest "
            "the document that covers it first."
        )
    return " ".join(parts)


def review_node(state: AgentState) -> AgentState:
    """Compose the final answer from sources and tool results."""
    if state.get("pending_approval_id"):
        answer = (
            _extractive_answer(state)
            + f" This needs a human approval before it can be completed — "
            f"approval {state['pending_approval_id']} is waiting. "
            f"Approve it at POST /approvals/{state['pending_approval_id']}/approve."
        )
        return {**state, "answer": answer, "status": "awaiting_approval",
                "llm_used": False}

    llm_answer: str | None = None
    if settings.llm_provider == "ollama" and state.get("sources"):
        passages = "\n\n".join(
            f"[{s['title']}] {s['text']}" for s in state["sources"][:3]
        )
        llm_answer = ollama_chat(
            settings.ollama_base_url,
            settings.llm_model,
            system="Answer only from the passages below. If they do not "
            "answer the question, say you could not find it. Cite the "
            "document title for each fact.",
            user=f"Passages:\n{passages}\n\nQuestion: {state['question']}",
        )
    answer = llm_answer or _extractive_answer(state)
    return {**state, "answer": answer, "status": "done",
            "llm_used": llm_answer is not None}


def build_graph():
    """Compile the planner → retrieval → executor → reviewer graph."""
    graph = StateGraph(AgentState)
    graph.add_node("plan", plan_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("execute", execute_node)
    graph.add_node("review", review_node)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "retrieve")
    graph.add_edge("retrieve", "execute")
    graph.add_edge("execute", "review")
    graph.add_edge("review", END)
    return graph.compile()


def run_agent(question: str, session_id: str = "default") -> dict:
    """Run one question through the graph and record it in session memory."""
    graph = build_graph()
    result = graph.invoke(
        {
            "question": question,
            "session_id": session_id,
            "plan": [],
            "sources": [],
            "tool_calls": [],
            "pending_approval_id": None,
            "answer": "",
            "status": "",
            "llm_used": False,
        }
    )
    sessions = app_state.get_session_store()
    sessions.add_turn(session_id, "user", question)
    sessions.add_turn(
        session_id,
        "assistant",
        result.get("answer", ""),
        extra={"status": result.get("status", ""), "sources": result.get("sources", [])},
    )
    return {
        "answer": result.get("answer", ""),
        "status": result.get("status", ""),
        "plan": result.get("plan", []),
        "sources": result.get("sources", []),
        "tool_calls": result.get("tool_calls", []),
        "pending_approval_id": result.get("pending_approval_id"),
        "llm_used": result.get("llm_used", False),
        "session_id": session_id,
    }
