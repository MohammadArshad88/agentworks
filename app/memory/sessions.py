"""Session memory: in-memory conversation history per session.

The default store is in-memory — it survives for the life of the API
process and is enough for Phase 2. If REDIS_URL is set and the ``redis``
package is installed, sessions are stored in Redis instead (same API);
if Redis is unreachable, the store logs a warning and falls back to
memory rather than failing a request. Phase 3 will make Redis the
documented default for multi-process runs.
"""

from __future__ import annotations

import json
import logging
import time

logger = logging.getLogger("agentworks")


class SessionStore:
    """Per-session turn history, memory-backed with optional Redis."""

    def __init__(self, redis_url: str = "") -> None:
        self._memory: dict[str, list[dict]] = {}
        self._redis = None
        self.backend = "memory"
        if redis_url:
            try:
                import redis  # type: ignore[import-not-found]

                client = redis.Redis.from_url(redis_url, socket_timeout=1.0)
                client.ping()
                self._redis = client
                self.backend = "redis"
            except Exception as exc:  # noqa: BLE001 - Redis is optional
                logger.warning("Redis unavailable (%s); using in-memory sessions", exc)

    def add_turn(
        self, session_id: str, role: str, content: str, extra: dict | None = None
    ) -> None:
        turn = {"role": role, "content": content, "ts": time.time()}
        if extra:
            turn.update(extra)
        if self._redis is not None:
            key = f"agentworks:session:{session_id}"
            self._redis.rpush(key, json.dumps(turn))
            return
        self._memory.setdefault(session_id, []).append(turn)

    def get_history(self, session_id: str) -> list[dict]:
        if self._redis is not None:
            key = f"agentworks:session:{session_id}"
            return [json.loads(item) for item in self._redis.lrange(key, 0, -1)]
        return list(self._memory.get(session_id, []))

    def list_sessions(self) -> list[str]:
        if self._redis is not None:
            keys = self._redis.keys("agentworks:session:*")
            return sorted(k.decode().split(":", 2)[2] for k in keys)
        return sorted(self._memory.keys())

    def clear(self) -> None:
        self._memory.clear()
        if self._redis is not None:
            for key in self._redis.keys("agentworks:session:*"):
                self._redis.delete(key)
