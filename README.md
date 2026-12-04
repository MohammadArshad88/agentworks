# agentworks

A production-style AI agent: answers questions from company documents via
RAG with source citations, and completes multi-step tasks through tools,
with human approval for sensitive actions.

> **Status: Phase 4 — streaming answers, favicon, deployment-ready (in review).**
> The agent answers from ingested documents, looks up records, creates
> tickets, and pauses sensitive actions for human approval. The full
> specification, recruiter screening guide, build plan, and interview
> basics are in the approved project document
> (`ai-agent-portfolio-project-document.pdf`). Phase 4 is built on `aw_dev`;
> nothing is pushed to `main` until Mohammad reviews it and says so.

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

| Layer | Phase 3 status |
|---|---|
| Interface + API (FastAPI) | ✅ `/`, `/health`, `/docs`, `/ask`, `/ask/stream` (SSE), `/chat`, `/ingest`, `/sessions`, `/approvals`, `/metrics`, `/stats` |
| React UI | ✅ Redesigned chat UI in `frontend/` (Vite, port 3000, proxies to :8000): chat + citations, approval approve/reject, session list, metrics panel, streaming answers word-by-word (POST /ask/stream, plain /ask fallback), favicon, suggestion chips, CHAT-0001 / REQ-0001 numbers |
| Agent (LangGraph) | ✅ Planner → retrieval → executor → reviewer (`app/agent/graph.py`) |
| Knowledge / RAG | ✅ Chunking, embeddings, SQLite vector store, citations; pgvector store behind `DATABASE_URL` |
| Tools + human approval | ✅ Record lookup, ticket create, email draft; send / refund / delete need approval |
| Data | ✅ Local SQLite store + in-memory sample records; PostgreSQL + pgvector is the live option when `DATABASE_URL` is set |
| Operations (tests, Docker, CI) | ✅ 39 pytest tests, ruff clean, evals (10 golden cases, 100%); Docker compose wires api + pgvector db, non-root image; CI runs lint + tests + evals + live pgvector test; deployment guide + demo script (Render + Vercel route, not live-deployed) |

Full architecture and the 6-layer diagram are in `docs/architecture.md`
and in the project document (pages 3–4).

## Project structure

```
agentworks/
├── app/                  # FastAPI app
│   ├── main.py           # app factory, routes, error handling
│   ├── core/
│   │   ├── config.py     # settings from env vars (pydantic-settings)
│   │   ├── logging.py    # structured logging setup
│   │   └── metrics.py    # per-request log (SQLite) + summary
│   ├── agent/
│   │   └── graph.py      # LangGraph planner → retrieval → executor → reviewer
│   ├── rag/              # chunking, embeddings, SQLite + pgvector stores, ingestion, Ollama LLM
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
│       ├── metrics.py    # GET /metrics, GET /stats
│       └── approvals.py  # GET /approvals, POST /approvals/{id}/approve|reject
├── data/
│   └── docs/             # 3 sample company documents (fictional, no real data)
├── evals/                # golden test set + runner + report
│   ├── golden.json       # 10 cases (returns, shipping, lookup, ticket, refund, refusal)
│   └── run_evals.py      # accuracy / citation coverage / refusal rate
├── frontend/             # React chat UI (Vite, port 3000 → proxies to :8000)
│   ├── src/App.jsx       # chat, citations, approval buttons, sessions, metrics
│   └── vite.config.js    # dev server + API proxy
├── tests/                # pytest suite (health, RAG, agent, approval gate, metrics, evals, pgvector)
├── docs/
│   └── architecture.md
├── Dockerfile
├── docker-compose.yml    # api + pgvector db wired; redis + ollama documented options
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
# Postgres (pgvector) at localhost:5432
```

`docker compose up` starts the API and the PostgreSQL + pgvector
database. By default the API still uses the local SQLite store — set
`DATABASE_URL=postgresql://agentworks:agentworks@localhost:5432/agentworks`
in `.env` (see `.env.example`) and restart, and the API uses pgvector
as its live vector store instead. If Postgres is unreachable, the API
logs a warning and falls back to SQLite rather than failing to start.
Ollama is expected on the host (`host.docker.internal:11434`); pull
the models on the host first, or uncomment the `ollama` service in
`docker-compose.yml` and set `OLLAMA_BASE_URL=http://ollama:11434`.

Docker was not run in this VM (no Docker there); it still needs
testing on a PC with Docker Desktop.

### React UI

```bash
# Terminal 1 — backend on :8000 (as above)
# Terminal 2 — frontend
cd frontend
npm install
npm run dev
# Open http://localhost:3000
```

The chat UI shows answers with citations and the tools the agent ran,
approve/reject buttons when an answer pauses for human approval, the
session list, and a metrics panel. The Vite dev server proxies API
calls to `http://localhost:8000`, so the backend must be running.

## Try it

Streaming (word-by-word, then a `done` event with sources):

```bash
curl -N -X POST http://localhost:8000/ask/stream -H "Content-Type: application/json" ^
  -d "{\"question\": \"What is the return window for unopened electronics?\"}"
```

The web UI uses `/ask/stream` and falls back to plain `/ask` if streaming fails.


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
ruff check app tests evals
python evals/run_evals.py
```

Phase 4: 39 tests — 2 health smoke tests, 6 RAG tests (chunking,
ingestion, retrieval/citations, no-relevant-doc), 4 agent tests
(happy path, order lookup + ticket, session memory, /chat alias),
5 approval-gate tests (blocked without approval, runs after approval,
reject runs nothing, refund, 404), 4 metrics tests (`/metrics`,
`/stats`, approval counts, store summary), 5 eval-scoring tests,
6 mocked pgvector tests (SQL, fallback to SQLite, missing psycopg),
plus 4 streaming tests (`/ask/stream` chunks + `done` event, refund still pauses, session recorded, `/ask` unchanged), 3 numbering tests (sequential CHAT-/REQ- numbers, old session id kept), and 1 live pgvector test that is skipped unless
`PGVECTOR_TEST_URL` is set. Tests use an in-memory vector store and
the hash embedding, so they run with no Ollama, no Docker, and no
network.

## Evals

```bash
python evals/run_evals.py
```

Runs the 10-case golden set in `evals/golden.json` (return windows
30d opened / 60d unopened, shipping, order lookup, duplicate-charge
ticket, refund pausing for approval, support hours, damaged-item
ticket, and one question with no evidence that must be refused) and
writes `evals/report.json`. Latest run: accuracy 100%, citation
coverage 100%, refusal rate 100%. CI fails the run if accuracy or
citation coverage drops below 80% or refusal rate below 100%.
Details in `evals/README.md`.

## Metrics / cost tracking

Every `/ask` and `/chat` run is logged to a local SQLite file
(`data/metrics.db`, gitignored) with latency, whether the LLM was
used, the embedding mode, retrieval scores, and tool calls, and a
matching `request_log` line goes to stdout.

```bash
curl http://localhost:8000/metrics
# {"requests": 1, "avg_latency_ms": 134.33, "llm_used_requests": 0,
#  "embedding_modes": {"hash": 1}, "approvals": {"pending": 0, ...},
#  "recent": [{...}]}
```

`GET /stats` returns the same summary. No external service is
involved; with Ollama running locally there is no per-request cost
to track beyond latency and LLM use.

## Configuration

All settings come from environment variables (see `.env.example`).
Phase 3 uses `APP_NAME`, `ENVIRONMENT`, `LOG_LEVEL`, `API_HOST`,
`API_PORT`, plus `LLM_PROVIDER` (default `ollama`), `LLM_MODEL`
(default `llama3.1:8b`), `OLLAMA_BASE_URL`
(default `http://localhost:11434`), `OLLAMA_EMBEDDING_MODEL`
(default `nomic-embed-text`), `EMBEDDING_MODE` (`auto` | `ollama` |
`hash`), `EMBEDDING_DIM` (384 for the hash embedding, 768 for
`nomic-embed-text` — must match the embedder, and is the pgvector
column width when `DATABASE_URL` is set), `VECTOR_STORE_PATH`
(default `data/vector_store.db`), `TOP_K` (default 4),
`METRICS_DB_PATH` (default `data/metrics.db`), and `DATABASE_URL`
(unset by default — set it to a Postgres URL to use the pgvector
store; a missing LLM key does **not** stop the API from starting,
and Ollama needs no key at all).

## PostgreSQL + pgvector

`app/rag/pgvector_store.py` implements the same store interface as
the SQLite store (`add_chunks`, `search`, counts), so the agent and
API never know which store is behind them. It is selected in
`app/state.py`: `DATABASE_URL` set → pgvector tried first, falling
back to SQLite with a warning if Postgres cannot be reached;
`DATABASE_URL` unset → SQLite. The schema is one `chunks` table with
a `vector(dim)` column, ranked with pgvector cosine distance
(`<=>`). `docker-compose.yml` runs the `pgvector/pgvector:pg16`
database; CI runs the live round-trip test against it. Postgres is
never required to run the API.

## What Phase 3 covers vs what comes next

**Phase 1:** project scaffold, FastAPI skeleton with health/docs,
env-based config, logging, error handling, Docker + compose skeleton,
CI skeleton, passing smoke tests. Verified on Mohammad's PC.

**Phase 2:** RAG ingestion + search with citations (SQLite
vector store, Ollama embeddings with a local hash fallback), LangGraph
planner → retrieval → executor → reviewer, record-lookup + ticket +
email-draft tools, human-approval gate for send / refund / delete,
in-memory session memory (Redis optional), 17 passing tests.

**Phase 3:** agent evals (10-case golden set, 100% accuracy /
citation coverage / refusal rate), logging + cost tracking
(`GET /metrics`, `/stats`, local SQLite request log), React chat UI
(`frontend/`, Vite, port 3000), PostgreSQL + pgvector as the live
vector store option behind `DATABASE_URL` (SQLite stays the default),
Docker/CI hardening (compose wires api + pgvector db, Dockerfile
healthcheck + sample docs, CI runs lint + tests + evals + live
pgvector test). 32 tests passing, ruff clean. Verified on
Mohammad's PC with Ollama (embedding mode `ollama`, 3 sample docs).

**Phase 4 (this):** streaming answers (`POST /ask/stream`, SSE,
word-sized chunks + a final `done` event with sources, tool calls
and status; the agent composes the full answer first, then streams
it — not live LLM token streaming yet), favicon for the frontend
tab (`frontend/public/favicon.svg`, teal AgentWorks mark), a
redesigned React UI (modern professional look, suggestion chips,
status pill, metrics grid), sequential chat/request numbers
(CHAT-0001, REQ-0001 — in-memory counters, restart from 0001 when
the server restarts; old random session ids still accepted), and
deployment-ready packaging (non-root Dockerfile, `.dockerignore`,
`docker-compose.yml` restart policies, `docs/deployment.md` for the
Render backend + Vercel frontend route, `docs/demo-script.md`).
**Not live-deployed:** no public URL, no hosting account, no auth
yet — CORS is wide open, so auth and a CORS restriction must come
before any real deployment. The final marketing-style README polish
is still deferred, and the push to `main` is only after Mohammad's
final review. 39 tests passing, ruff clean.
