"""Per-request logging and cost tracking (Phase 3).

Every /ask and /chat run is recorded in a local SQLite file
(``data/metrics.db`` by default, ``:memory:`` in tests) — no external
service. Each record holds the latency, whether the LLM was used,
the embedding mode, the retrieval scores, and the tool calls, so a
run can be costed and debugged after the fact. ``GET /metrics``
(or ``/stats``) summarises the log: request counts, average latency,
approval counts, and the most recent requests.

No question text is sent anywhere; the log lives on disk next to the
vector store and is gitignored.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
import uuid
from pathlib import Path

logger = logging.getLogger("agentworks.metrics")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS request_logs (
    id TEXT PRIMARY KEY,
    ts REAL NOT NULL,
    endpoint TEXT NOT NULL,
    question TEXT NOT NULL,
    latency_ms REAL NOT NULL,
    llm_used INTEGER NOT NULL,
    embedding_mode TEXT NOT NULL,
    retrieval_scores TEXT NOT NULL,
    tool_calls TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_request_logs_ts ON request_logs(ts);
"""


class MetricsStore:
    """SQLite-backed per-request log with a summary view."""

    def __init__(self, path: str = "data/metrics.db") -> None:
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def record(
        self,
        endpoint: str,
        question: str,
        latency_ms: float,
        llm_used: bool,
        embedding_mode: str,
        retrieval_scores: list[float],
        tool_calls: list[str],
        status: str,
    ) -> str:
        """Append one request record; returns its id."""
        request_id = f"req-{uuid.uuid4().hex[:12]}"
        with self._lock:
            self._conn.execute(
                "INSERT INTO request_logs (id, ts, endpoint, question, latency_ms,"
                " llm_used, embedding_mode, retrieval_scores, tool_calls, status)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    request_id,
                    time.time(),
                    endpoint,
                    question[:500],
                    round(float(latency_ms), 2),
                    1 if llm_used else 0,
                    embedding_mode,
                    json.dumps([round(float(s), 4) for s in retrieval_scores]),
                    json.dumps(tool_calls),
                    status,
                ),
            )
            self._conn.commit()
        logger.info(
            "request_log id=%s endpoint=%s latency_ms=%.1f llm_used=%s "
            "embedding_mode=%s retrieval_scores=%s tool_calls=%s status=%s",
            request_id,
            endpoint,
            latency_ms,
            llm_used,
            embedding_mode,
            retrieval_scores,
            tool_calls,
            status,
        )
        return request_id

    def summary(self) -> dict:
        """Aggregate counts over all recorded requests."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT COUNT(*), AVG(latency_ms), SUM(llm_used),"
                " COUNT(DISTINCT endpoint) FROM request_logs"
            ).fetchone()
            mode_rows = self._conn.execute(
                "SELECT embedding_mode, COUNT(*) FROM request_logs"
                " GROUP BY embedding_mode"
            ).fetchall()
            endpoint_rows = self._conn.execute(
                "SELECT endpoint, COUNT(*) FROM request_logs GROUP BY endpoint"
            ).fetchall()
        total = int(rows[0] or 0)
        return {
            "requests": total,
            "avg_latency_ms": round(float(rows[1]), 2) if rows[1] is not None else 0.0,
            "llm_used_requests": int(rows[2] or 0),
            "embedding_modes": {mode: int(n) for mode, n in mode_rows},
            "requests_by_endpoint": {ep: int(n) for ep, n in endpoint_rows},
        }

    def recent(self, limit: int = 10) -> list[dict]:
        """Most recent requests, newest first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, ts, endpoint, question, latency_ms, llm_used,"
                " embedding_mode, retrieval_scores, tool_calls, status"
                " FROM request_logs ORDER BY ts DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "request_id": row[0],
                "timestamp": row[1],
                "endpoint": row[2],
                "question": row[3],
                "latency_ms": row[4],
                "llm_used": bool(row[5]),
                "embedding_mode": row[6],
                "retrieval_scores": json.loads(row[7]),
                "tool_calls": json.loads(row[8]),
                "status": row[9],
            }
            for row in rows
        ]
