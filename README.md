# agentworks

A production-style AI agent: answers questions from company documents via
RAG with source citations, and completes multi-step tasks through tools,
with human approval for sensitive actions.

> **Status: Phase 1 — API skeleton (in progress).** This is not the finished
> project. The full specification, recruiter screening guide, build plan,
> and interview basics are in the approved project document
> (`ai-agent-portfolio-project-document.pdf`). Phase 1 is published here;
> later phases land only after review.

## Repository name

The repository is named **`agentworks`** — lowercase, one word — everywhere:
this folder, the Python package name in `pyproject.toml`, the service name
returned by `/` and `/health`, the Docker image (`agentworks:phase1`), and
the CI workflow. The display title is "AgentWorks" only in prose.

## Architecture

```
User request → FastAPI API → (Phase 2) LangGraph agent → RAG + tools
                 → approval gate if sensitive → answer with sources
```

| Layer | Phase 1 status |
|---|---|
| Interface + API (FastAPI) | ✅ Skeleton: `/`, `/health`, `/docs` |
| Agent (LangGraph) | ⏳ Phase 2 |
| Knowledge / RAG (pgvector) | ⏳ Phase 2–3 |
| Tools + human approval | ⏳ Phase 2 |
| Data (PostgreSQL, Redis) | ⏳ Phase 2–3 (placeholders in `docker-compose.yml`) |
| Operations (tests, Docker, CI) | ✅ Skeleton: pytest, Dockerfile, GitHub Actions |

Full architecture and the 6-layer diagram are in `docs/architecture.md`
and in the project document (pages 3–4).

## Project structure

```
agentworks/
├── app/                  # FastAPI app
│   ├── main.py           # app factory, routes, error handling
│   ├── core/
│   │   ├── config.py     # settings from env vars (pydantic-settings)
│   │   └── logging.py    # structured logging setup
│   └── api/
│       └── health.py     # GET /health
├── tests/                # pytest suite (Phase 1: health smoke tests)
├── docs/
│   └── architecture.md
├── Dockerfile
├── docker-compose.yml    # api now; db (pgvector) + redis placeholders
├── .env.example          # copy to .env; never commit a real .env
├── requirements.txt
├── pyproject.toml
└── .github/workflows/ci.yml
```

## Setup — run locally

Prerequisites: Python 3.11+ (3.12 used here), Git. Docker Desktop for the
Docker path.

```bash
git clone <repo-url>        # repo name: agentworks
cd agentworks
cp .env.example .env        # fill in values only when a phase needs them
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
# Development server (auto-reload)
uvicorn app.main:app --reload --port 8000
```

Then open:

- API: http://localhost:8000
- Health: http://localhost:8000/health → `{"status": "ok", ...}`
- API docs: http://localhost:8000/docs

### With Docker

```bash
docker compose up --build
# API at http://localhost:8000 — same endpoints as above
```

Docker is not available in every environment; the Python path above is the
verified one for Phase 1. The `db` (PostgreSQL + pgvector) and `redis`
services in `docker-compose.yml` are commented out until Phases 2–3 wire
them in.

## Tests

```bash
pytest -q
ruff check app tests
```

## Configuration

All settings come from environment variables (see `.env.example`).
Phase 1 uses only `APP_NAME`, `ENVIRONMENT`, `LOG_LEVEL`, `API_HOST`,
`API_PORT`. LLM keys, `DATABASE_URL`, and `REDIS_URL` are placeholders
for later phases — a missing LLM key does **not** stop the Phase 1 API
from starting.

## What Phase 1 covers vs what comes next

**Phase 1 (this):** project scaffold, FastAPI skeleton with health/docs,
env-based config, logging, error handling, Docker + compose skeleton,
CI skeleton, passing smoke tests.

**Phase 2:** RAG ingestion + search with citations, LangGraph
planner/executor, tools, human-approval gate, session memory.

**Phase 3:** tests + agent evals, logging/cost tracking, React UI,
Docker/CI hardening.

**Phase 4:** deployment, demo, staged publishing to GitHub over 3–4 days
— only after Mohammad's final review.
