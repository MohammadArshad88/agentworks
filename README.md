# agentworks

A production-style AI agent: answers questions from company documents via
RAG with source citations, and completes multi-step tasks through tools,
with human approval for sensitive actions.

> **Status: Phase 2 — RAG + LangGraph agent (in review).** The agent
> answers from ingested documents, looks up records, creates tickets,
> and pauses sensitive actions for human approval. The full
> specification, recruiter screening guide, build plan, and interview
> basics are in the approved project document
> (`ai-agent-portfolio-project-document.pdf`). Phase 2 is built locally;
> nothing is pushed until Mohammad reviews it.

## Repository name

The repository is named **`agentworks`** — lowercase, one word — everywhere:
this folder, the Python package name in `pyproject.toml`, the service name
returned by `/` and `/health`, the Docker image (`agentworks:phase1`), and
the CI workflow. The display title is "AgentWorks" only in prose.

## Architecture

```
User request → FastAPI API → LangGraph agent (planner → retrieval → executor → reviewer)
                 → approval gate if sensitive → answer with sources
```

| Layer | Phase 2 status |
|---|---|
| Interface + API (FastAPI) | ✅ `/`, `/health`, `/docs`, `/ask`, `/chat`, `/ingest`, `/sessions`, `/approvals` |
| Agent (LangGraph) | ✅ Planner → retrieval → executor → reviewer (`app/agent/graph.py`) |
| Knowledge / RAG | ✅ Chunking, embeddings, SQLite vector store, citations |
| Tools + human approval | ✅ Record lookup, ticket create, email draft; send / refund / delete need approval |
| Data | ✅ Local SQLite store + in-memory sample records; PostgreSQL + pgvector is the production option in `docker-compose.yml` |
| Operations (tests, Docker, CI) | ✅ 17 pytest tests, ruff clean; Docker files present, not yet tested |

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
│   ├── agent/
│   │   └── graph.py      # LangGraph planner → retrieval → executor → reviewer
│   ├── rag/              # chunking, embeddings, SQLite vector store, ingestion, Ollama LLM
│   ├── tools/
│   │   └── records.py    # record lookup, tickets, email (sensitive tools flagged)
│   ├── memory/
│   │   └── sessions.py   # in-memory session history (Redis optional)
│   ├── approvals/
│   │   └── store.py      # human approval gate
│   └── api/
│       ├── health.py     # GET /health
│       ├── ingest.py     # POST /ingest, POST /ingest/sample, GET /ingest/status
│       ├── ask.py        # POST /ask, POST /chat, GET /sessions
│       └── approvals.py  # GET /approvals, POST /approvals/{id}/approve|reject
├── data/
│   └── docs/             # 3 sample company documents (fictional, no real data)
├── tests/                # pytest suite (health, RAG, agent, approval gate)
├── docs/
│   └── architecture.md
├── Dockerfile
├── docker-compose.yml    # api now; db (pgvector) + redis + ollama documented options
├── .env.example          # copy to .env; never commit a real .env
├── requirements.txt
├── pyproject.toml
└── .github/workflows/ci.yml
```

## Setup — run locally

Prerequisites: Python 3.11+ (3.12 used here), Git. Docker Desktop for the
Docker path. Ollama for the LLM / embeddings — optional, see below.

```bash
git clone -b beta-version https://github.com/MohammadArshad88/agentworks.git
cd agentworks
copy .env.example .env        # Windows; on macOS/Linux: cp .env.example .env
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### Ollama (optional, recommended)

Phase 2 works without Ollama — it falls back to a local hash embedding
and answers quoted from the retrieved passages. With Ollama running,
it uses real embeddings and drafts answers with the local model.

1. Install Ollama: https://ollama.com/download
2. Pull the models:
   ```bash
   ollama pull llama3.1:8b
   ollama pull nomic-embed-text
   ```
3. Make sure Ollama is running (`http://localhost:11434`). Check it in
   the API: `GET /ingest/status` shows `ollama_reachable` and the
   `embedding_mode` (`ollama` or `hash`).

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

Docker is not available in every environment; the Python path above is
the verified one for Phases 1–2. The `db` (PostgreSQL + pgvector),
`redis`, and `ollama` services in `docker-compose.yml` are commented
out — they are the production options, not wired into the Phase 2
default run.

## Try it

```bash
# 1. Ingest the sample documents (3 fictional company docs)
curl -X POST http://localhost:8000/ingest/sample

# 2. Ask a knowledge question — answer comes with citations
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" ^
  -d "{\"question\": \"What is the return window for opened electronics?\"}"

# 3. Ask for a task — the agent looks up the order and opens a ticket
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" ^
  -d "{\"question\": \"Customer Ava Patel was charged twice for order ORD-1001, open a ticket\"}"

# 4. Ask for a sensitive action — it pauses for approval, nothing runs yet
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" ^
  -d "{\"question\": \"Refund order ORD-1001 for Ava Patel\"}"
# → status "awaiting_approval", with a pending_approval_id

# 5. Approve it (or reject it — rejecting runs nothing)
curl -X POST http://localhost:8000/approvals/APR-0001/approve
curl http://localhost:8000/approvals
```

On Windows PowerShell, use `Invoke-RestMethod` instead of `curl`, or
use the interactive docs at http://localhost:8000/docs.

Sample records the agent can look up: customers CUST-101 Ava Patel,
CUST-102 Liam Chen, CUST-103 Maya Rao; orders ORD-1001, ORD-1002,
ORD-1003. All fictional sample data.

## Tests

```bash
pytest -q
ruff check app tests
```

Phase 2: 17 tests — 2 health smoke tests, 6 RAG tests (chunking,
ingestion, retrieval/citations, no-relevant-doc), 4 agent tests
(happy path, order lookup + ticket, session memory, /chat alias),
5 approval-gate tests (blocked without approval, runs after approval,
reject runs nothing, refund, 404). Tests use an in-memory vector
store and the hash embedding, so they run with no Ollama, no Docker,
and no network.

## Configuration

All settings come from environment variables (see `.env.example`).
Phase 2 uses `APP_NAME`, `ENVIRONMENT`, `LOG_LEVEL`, `API_HOST`,
`API_PORT`, plus `LLM_PROVIDER` (default `ollama`), `LLM_MODEL`
(default `llama3.1:8b`), `OLLAMA_BASE_URL`
(default `http://localhost:11434`), `OLLAMA_EMBEDDING_MODEL`
(default `nomic-embed-text`), `EMBEDDING_MODE` (`auto` | `ollama` |
`hash`), `VECTOR_STORE_PATH` (default `data/vector_store.db`),
`TOP_K` (default 4). LLM keys, `DATABASE_URL`, and `REDIS_URL` are
placeholders for later phases — a missing LLM key does **not** stop
the API from starting, and Ollama needs no key at all.

## What Phase 2 covers vs what comes next

**Phase 1:** project scaffold, FastAPI skeleton with health/docs,
env-based config, logging, error handling, Docker + compose skeleton,
CI skeleton, passing smoke tests. Verified on Mohammad's PC.

**Phase 2 (this):** RAG ingestion + search with citations (SQLite
vector store, Ollama embeddings with a local hash fallback), LangGraph
planner → retrieval → executor → reviewer, record-lookup + ticket +
email-draft tools, human-approval gate for send / refund / delete,
in-memory session memory (Redis optional), 17 passing tests.

**Phase 3:** agent evals, logging/cost tracking, React UI,
PostgreSQL + pgvector as the live vector store, Docker/CI hardening.

**Phase 4:** deployment, demo, staged publishing to GitHub
— only after Mohammad's final review.
