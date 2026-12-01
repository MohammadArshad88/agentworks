"""AgentWorks FastAPI application — Phase 3.

What exists in Phase 3:
- GET /        — service info
- GET /health — health check (used by Docker / deployment)
- GET /docs   — automatic OpenAPI docs (FastAPI built-in)
- POST /ingest, POST /ingest/sample, GET /ingest/status — RAG ingestion
- POST /ask, POST /chat — LangGraph agent (planner → retrieval →
  executor → reviewer), answers with source citations
- GET /sessions, GET /sessions/{id} — session memory
- GET /approvals, POST /approvals/{id}/approve|reject — human approval
  gate for sensitive actions (send email, refund, delete)
- GET /metrics, GET /stats — per-request log summary (latency, LLM
  use, embedding mode, approval counts)
- Evals: evals/golden.json + evals/run_evals.py (accuracy, citation
  coverage, refusal-on-no-evidence rate)
- React chat UI in frontend/ (Vite, port 3000, proxies to :8000)
- PostgreSQL + pgvector as the live vector store option, behind
  DATABASE_URL; SQLite stays the default

What does NOT exist yet (Phase 4):
- Deployment / live demo
"""

from fastapi import FastAPI, Request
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

app = FastAPI(
    title="AgentWorks",
    description="Production-style AI agent: RAG, tool-calling, human-in-the-loop approval.",
    version=__version__,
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
