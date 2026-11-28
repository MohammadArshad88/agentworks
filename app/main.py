"""AgentWorks FastAPI application — Phase 1 skeleton.

What exists in Phase 1:
- GET /        — service info
- GET /health — health check (used by Docker / deployment)
- GET /docs   — automatic OpenAPI docs (FastAPI built-in)

What does NOT exist yet (later phases):
- /chat, RAG, LangGraph agent, tools, approval gate (Phase 2)
- database / vector store / Redis wiring (Phases 2-3)
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import __version__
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
