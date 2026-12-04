"""Health endpoint — the first endpoint, and the one deployment checks.

Kept dependency-free (no DB / LLM / cache) on purpose: a health check must
answer even when a downstream service is down, so it never touches them.
"""

from fastapi import APIRouter

from app import __version__
from app.core.config import settings

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": __version__,
        "environment": settings.environment,
    }
