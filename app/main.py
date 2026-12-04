"""AgentWorks FastAPI application — Phase 4.

What exists in Phase 4:
- GET /        — service info
- GET /health — health check (used by Docker / deployment)
- GET /docs   — automatic OpenAPI docs (FastAPI built-in)
- POST /ingest, POST /ingest/sample, GET /ingest/status — RAG ingestion
- POST /ask, POST /chat — LangGraph agent (planner → retrieval →
  executor → reviewer), answers with source citations
- POST /ask/stream — the same agent run, answer sent as Server-Sent
  Events in word-sized chunks, then a final event with sources,
  tool calls, status and any pending approval (Phase 4; the agent
  composes the full answer first, then streams it — not live LLM
  token streaming yet)
- GET /sessions, GET /sessions/{id} — session memory
- GET /approvals, POST /approvals/{id}/approve|reject — human approval
  gate for sensitive actions (send email, refund, delete)
- GET /metrics, GET /stats — per-request log summary (latency, LLM
  use, embedding mode, approval counts)
- Evals: evals/golden.json + evals/run_evals.py (accuracy, citation
  coverage, refusal-on-no-evidence rate)
- React chat UI in frontend/ (Vite, port 3000, proxies to :8000),
  streaming answers word-by-word with a plain /ask fallback, and a
  favicon (frontend/public/favicon.svg)
- PostgreSQL + pgvector as the live vector store option, behind
  DATABASE_URL; SQLite stays the default
- Deployment-ready (not live-deployed): non-root Dockerfile,
  .dockerignore, docs/deployment.md (Render + Vercel route),
  docs/demo-script.md

What does NOT exist yet:
- A live public deployment (no public URL, no hosting account)
- Authentication / authorisation — no login, no API key check;
  CORS is wide open. Add auth and restrict CORS before any real
  deployment.
- The final marketing-style README polish (deferred by Mohammad)
"""

import inspect

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api import approvals as approvals_router
from app.api import ask as ask_router
from app.api import ingest as ingest_router
from app.api import metrics as metrics_router
from app.api.health import router as health_router
from app.core.config import settings
from app.core.logging import setup_logging

logger = setup_logging(settings.log_level)

# FastAPI 0.162+ ships native OpenTelemetry telemetry, but its
# telemetry code calls opentelemetry's get_logger() with positional
# arguments that opentelemetry-api 1.46 does not accept, so every
# request crashes with "get_logger() takes 1 positional argument".
# That is what broke CI on 2026-12-04 (FastAPI 0.165.1, 25 tests
# failed, install and lint still passed). AgentWorks does not use
# OpenTelemetry — it has its own /metrics log — so telemetry is
# switched off here. The guard keeps older FastAPI versions working
# too: they have no "telemetry" argument, so nothing is passed.
_fastapi_kwargs: dict = {}
if "telemetry" in inspect.signature(FastAPI.__init__).parameters:
    _fastapi_kwargs["telemetry"] = {
        "tracing": False,
        "metrics": False,
        "logs": False,
    }

app = FastAPI(
    title="AgentWorks",
    description="Production-style AI agent: RAG, tool-calling, human-in-the-loop approval.",
    version=__version__,
    **_fastapi_kwargs,
)
# CORS: the Expo web build runs in a browser on another origin
# (localhost:8081), so the browser blocks API calls without this.
# Native mobile apps are not affected by CORS. This is a local demo
# backend with no auth and sample data only — restrict the origins
# before any real deployment.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health_router)
app.include_router(ingest_router.router)
app.include_router(ask_router.router)
app.include_router(approvals_router.router)
app.include_router(metrics_router.router)


@app.get("/")
def root() -> dict:
    return {
        "service": settings.app_name,
        "version": __version__,
        "environment": settings.environment,
        "docs": "/docs",
        "health": "/health",
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Never leak a stack trace / internal detail to the client.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Check the server logs for the request."},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.environment == "development",
    )
