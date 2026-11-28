"""LLM client: Ollama chat, with a clear None when it is unavailable.

The agent never depends on the LLM being present. When Ollama is
running, the reviewer node asks it to draft a grounded answer from the
retrieved passages. When it is not, the reviewer uses the extractive
answer (quoted passages + tool results) instead, and says so in the
run log. No API key is used for Ollama.
"""

from __future__ import annotations

import httpx


def ollama_chat(
    base_url: str,
    model: str,
    system: str,
    user: str,
    timeout: float = 15.0,
) -> str | None:
    """Ask Ollama's /api/chat; return the reply text, or None on failure."""
    try:
        response = httpx.post(
            f"{base_url.rstrip('/')}/api/chat",
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "stream": False,
            },
            timeout=timeout,
        )
        response.raise_for_status()
        return str(response.json()["message"]["content"]).strip() or None
    except Exception:
        return None


def ollama_reachable(base_url: str) -> bool:
    """True when Ollama answers /api/tags — a cheap liveness check."""
    try:
        response = httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=2.0)
        return response.status_code == 200
    except Exception:
        return False
