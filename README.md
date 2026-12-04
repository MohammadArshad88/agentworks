# AgentWorks

[![CI](https://github.com/MohammadArshad88/agentworks/actions/workflows/ci.yml/badge.svg)](https://github.com/MohammadArshad88/agentworks/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-agent-1C3C3C.svg)](https://www.langchain.com/langgraph)
[![React](https://img.shields.io/badge/React-18-61DAFB.svg?logo=react&logoColor=black)](https://react.dev/)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED.svg?logo=docker&logoColor=white)](https://www.docker.com/)

**An AI agent that answers customer questions from your own documents — with sources — and does the routine support work, while a human stays in charge of anything risky.**

AgentWorks is a production-style support agent, not a chatbot demo. A customer asks a question in plain language, the agent finds the answer in the company's own documents and shows exactly where it came from, and when the job needs doing — look up an order, open a ticket, draft an email — it does it. When the job is sensitive, like a refund or sending an email, it stops and waits for a human to approve or reject it. Nothing risky runs on its own.

> **Status: v0.4.0 — Phase 4 complete, on the `main` branch.** The agent is
> built, tested and verified on a local PC with Ollama. It is
> deployment-ready, but **not live-deployed yet** — there is no public URL.
> See [docs/deployment.md](docs/deployment.md) for the planned route.

## How a business uses it

Every use case below is something the agent actually does today, against
the sample company documents and records shipped in this repo. Swap in
your own documents and records, and the same flows work for your business.

**Answer the questions support gets asked all day, instantly and with proof.**
A customer asks about a return, a delivery time or support hours, and gets
an answer in seconds, with the document, chunk and score cited underneath
it — instead of waiting in a queue for an agent to look it up. If the
documents don't cover the question, the agent says so instead of guessing.
That is how it saves time: the routine questions stop reaching your team,
and the ones that do reach them arrive with the context already found.

**Turn a complaint into a ticket without a human touching it.**
"Customer Ava Patel was charged twice for order ORD-1001, open a ticket."
The agent looks up the order, confirms the duplicate charge, and opens a
ticket (`TKT-…`) — the same steps a support agent would take, done in one
message.

**Keep refunds and emails under human control.**
"Refund order ORD-1001 for Ava Patel." The agent does not refund. It
creates an approval request (`APR-0001`) and waits. A human clicks
Approve and the refund runs exactly once, or clicks Reject and nothing
runs. Sending an email and deleting a record work the same way. This is
the part that makes the agent safe to put in front of real customers:
speed where it is safe, a human where it matters.

**Give every conversation a number you can follow up on.**
Every new chat is numbered in order — `CHAT-0001`, `CHAT-0002` — and
every question gets a request number — `REQ-0001`, `REQ-0002` — shown
in the chat UI. No random letters to copy-paste wrong.

## See it in action

These are the real sample flows, using the three fictional company
documents and three fictional customers shipped in `data/docs/` and the
sample records (Ava Patel, Liam Chen, Maya Rao; orders ORD-1001–1003).

| You ask | The agent does |
|---|---|
| What is the return window for unopened electronics? | Answers **60 days**, citing the Returns and Refunds Policy |
| What is the return window for opened electronics? | Answers **30 days**, citing the same policy |
| How long does standard shipping take? | Answers **3 to 5 business days**, citing the Shipping Policy |
| Customer Ava Patel was charged twice for order ORD-1001, open a ticket | Looks up the order and opens a ticket |
| Refund order ORD-1001 for Ava Patel | Pauses as `awaiting_approval` (`APR-0001`) until a human approves or rejects it |
| What is the warranty on a Mars rover battery? | Refuses — the documents say nothing about it, so it says it couldn't find anything instead of inventing an answer |

## How it works

```
You → React chat UI → FastAPI API → LangGraph agent
                                        (Plan → Retrieve → Execute → Review)
                                          ↓
              RAG (your documents) · Tools (orders, tickets, email)
              · Memory (past turns) · Approval gate (a human decides)
```

The agent works in four steps, always in that order: **Plan** — what kind
of question is this? **Retrieve** — find the matching passages in the
documents. **Execute** — use a tool if one is needed. **Review** — write
the answer only from what it actually found, and attach the sources.

Full architecture, with the diagram and why each part is there:
[docs/architecture.md](docs/architecture.md),
[docs/architecture-diagram-v2.png](docs/architecture-diagram-v2.png),
[docs/architecture-why-we-use-it.md](docs/architecture-why-we-use-it.md).

## What's inside

| Part | What it does |
|---|---|
| **RAG with citations** | Documents are cut into 800-character chunks, embedded, and searched. Every answer cites its document, chunk and score. |
| **LangGraph agent** | Planner → retrieval → executor → reviewer, in `app/agent/graph.py`. |
| **Tools + human approval gate** | Safe tools run straight away: look up a customer or order, create a ticket, draft an email. Sensitive tools — send email, refund, delete — pause for approval (`APR-0001`, …). Approve runs once; reject runs nothing; deciding twice is refused. |
| **Session memory** | Each chat keeps its turns, so follow-up questions still make sense. Redis is an option via `REDIS_URL`. |
| **React chat UI** | Chat with citations, Approve/Reject buttons, session list, metrics panel, suggestion chips. Answers stream in word by word over `POST /ask/stream`, with a plain `/ask` fallback. |
| **Metrics and evals** | Every request is timed and logged (`GET /metrics`, `GET /stats`). A 10-case golden set scores accuracy, citation coverage and refusal rate. |
| **PostgreSQL + pgvector (option)** | Set `DATABASE_URL` and the same store interface runs on Postgres with pgvector. SQLite stays the default; if Postgres can't be reached, it falls back to SQLite with a warning. |
| **Tests and CI** | 39 tests passing, 1 skipped (the live pgvector test, needs `PGVECTOR_TEST_URL`). Ruff clean. CI runs lint and tests on every push. |
| **Docker** | Non-root image with a `/health` healthcheck; `docker-compose.yml` wires the API and the pgvector database. |

## The live stack — five pieces

A live deployment needs all five. Locally, the last three run on your own
PC for free with Ollama; live, the LLM needs a hosted provider, because
Ollama does not run on Render or Vercel.

| Piece | Local (today) | Live (planned) |
|---|---|---|
| Frontend | React/Vite on :3000 | Vercel (free) |
| Backend | FastAPI on :8000 | Render (free tier) |
| LLM | Ollama `llama3.1:8b`, local | A hosted model — to be decided, not wired yet |
| Embeddings | Ollama `nomic-embed-text`, or the built-in hash fallback | Hash fallback, or a hosted embedding model |
| Database | SQLite file `data/vector_store.db` | SQLite, or free Postgres + pgvector |

See [docs/deployment.md](docs/deployment.md) for the exact route and
environment variables. Nothing there is deployed yet, and no hosting
account has been created.

## Deploy live

This is the planned live route — Render for the backend, Vercel for
the frontend, Groq for the LLM, all on free tiers, no money spent.
It is **not deployed yet**. Live deployment will happen another day.

**Honest note — read this before you start:** two pieces of wiring
are **not yet built in the code**, so this is not a one-click deploy
from this README. The Groq provider is not in the code yet — Ollama
is still the only LLM provider wired up (`ollama | openai |
anthropic` in `app/core/config.py`), and there is no `GROQ_API_KEY`
setting. And the frontend has no `VITE_API_URL` setting yet — it
still proxies API calls to `http://localhost:8000` in the Vite dev
server (`frontend/vite.config.js`). Both need to be added first
(Groq as a provider next to Ollama, and a `VITE_API_URL` setting so
the live frontend talks to the Render backend), then tested locally,
and only then do the steps below work end to end. The full guide in
[docs/deployment.md](docs/deployment.md) says the same thing.

### The five pieces, live

| Piece | Live service | Cost |
|---|---|---|
| Frontend | React/Vite → Vercel | Free |
| Backend | FastAPI → Render | Free tier |
| LLM | Groq, model `openai/gpt-oss-20b` | Free, no credit card |
| Embeddings | Built-in hash fallback (`EMBEDDING_MODE=hash`, `EMBEDDING_DIM=384`) | Free, no key needed |
| Database | SQLite (default), or Neon free Postgres + pgvector | Free |

**LLM — Groq.** Get a free key at console.groq.com (sign up, API
Keys → Create API Key, name it `agentworks-live`). Copy the key
starting `gsk_...` — you only see it once. **Never put it in code
or in GitHub.** It goes only in your local `.env` for testing and in
Render's environment variables for live. Free limits on
`openai/gpt-oss-20b`: 30 requests a minute, 1,000 requests a day,
200,000 tokens a day — plenty for a portfolio demo. The old Llama
models are no longer on Groq's free tier, which is why this project
uses `gpt-oss-20b`.

**Embeddings.** The simplest free choice is the hash fallback
already in the code: `EMBEDDING_MODE=hash`, `EMBEDDING_DIM=384`.
Retrieval and citations still work, and no key is needed. The other
free option is Google Gemini's embedding model (free tier), if real
embeddings are wanted later. Set the embedding size **before the
first ingest** — it is the vector width, and changing it afterwards
means deleting the store and re-ingesting.

**Database.** SQLite is the default and needs no setup, but on
Render's free tier the disk is ephemeral — ingested documents are
lost on a restart or redeploy, so re-run `POST /ingest/sample`
after each deploy. For a database that survives restarts, use Neon
free Postgres + pgvector: create a project at neon.tech, copy the
connection string, and set it as `DATABASE_URL`. Keep
`EMBEDDING_DIM=384` with the hash embedding — that is also the
pgvector column width.

### Step 1 — Backend on Render

1. Go to render.com and sign up with GitHub.
2. **New → Web Service** → connect this repo,
   `MohammadArshad88/agentworks`.
3. Branch: `main` (the finished production version).
4. Settings: Runtime **Python**, Build Command
   `pip install -r requirements.txt`, Start Command
   `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Instance
   Type **Free**, Health Check Path `/health`.
5. Environment variables — add these exactly:
   ```
   ENVIRONMENT=production
   LOG_LEVEL=INFO
   LLM_PROVIDER=groq
   LLM_MODEL=openai/gpt-oss-20b
   GROQ_API_KEY=gsk_paste_your_key_here
   EMBEDDING_MODE=hash
   EMBEDDING_DIM=384
   DATABASE_URL=postgresql://... (only if you set up Neon; leave it out for SQLite)
   ```
6. Click **Create Web Service**. The first build takes a few
   minutes. Save the URL, like
   `https://agentworks-xxxx.onrender.com`.

Free-tier warning: Render sleeps after about 15 minutes with no
traffic, so the first visit after a pause takes about 50 seconds to
wake up. One free service running all month fits inside the 750
free hours.

Check it: open `https://agentworks-xxxx.onrender.com/health` — it
should return `{"status": "ok", "version": "0.4.0"}`.

### Step 2 — Frontend on Vercel

1. Go to vercel.com and sign up with GitHub.
2. **Add New → Project** → import
   `MohammadArshad88/agentworks`.
3. Settings: Framework Preset **Vite**, Root Directory `frontend`,
   Build Command `npm run build`, Output Directory `dist`.
4. Environment variable:
   ```
   VITE_API_URL=https://agentworks-xxxx.onrender.com
   ```
   Use the exact Render URL from Step 1, with **no trailing
   slash**.
5. Click **Deploy**. You will get a URL like
   `https://agentworks-xxxx.vercel.app`.

### Step 3 — Test it live

1. Open the Vercel URL.
2. Click **Ingest sample docs** — it should say 3 docs, 3 chunks.
3. Ask: *"What is the return window for unopened electronics?"* —
   it should answer **60 days**, with a citation, header
   **CHAT-0001**.
4. Ask: *"Refund order ORD-1001 for Ava Patel"* — it should pause
   for approval, then approve it from the Approvals tab.
5. Check the answer streams in word by word, and check
   `/health` on the Render URL shows `0.4.0`.

If the frontend shows an error, check `VITE_API_URL` first — no
trailing slash — and redeploy Vercel after changing it.

### Warnings before going live

- **No auth yet, and CORS is wide open**
  (`allow_origins=["*"]` in `app/main.py`). Anyone with the URL can
  ask questions, ingest documents and approve refunds. That is fine
  for a portfolio demo with fictional data, but do not put any real
  customer data in it.
- **Sample data only.** The three documents and three customers /
  orders are fictional. Never put real customer data, real orders or
  real email credentials into a deployed copy.
- **No secrets in the repo.** Keys and passwords go in the hosting
  dashboard's environment variables only, never in code, never in a
  committed `.env`. `.env` is gitignored; `.env.example` holds
  placeholders only.

## Quickstart — run it locally

Prerequisites: Python 3.11+ (3.12 used here), Git, Node.js. Ollama is
recommended for real answers — without it, the agent still works using
the hash embedding and quoted passages.

```bash
git clone https://github.com/MohammadArshad88/agentworks.git
cd agentworks
# Clone defaults to main, the finished production version.
copy .env.example .env        # Windows; on macOS/Linux: cp .env.example .env
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### Ollama

1. Install Ollama: https://ollama.com/download
2. Pull the models:
   ```bash
   ollama pull llama3.1:8b
   ollama pull nomic-embed-text
   ```
3. In `.env`, set the embedding size to match Ollama's model
   (**before the first ingest**):
   ```
   EMBEDDING_DIM=768
   ```
   Leave it at 384 only if you are using the hash embedding fallback.
4. Make sure Ollama is running (`http://localhost:11434`).
   `GET /ingest/status` shows `ollama_reachable` and `embedding_mode`
   (`ollama` or `hash`).

### Run it

```bash
# Terminal 1 — backend
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 for the chat UI,
http://localhost:8000/docs to try the API, and
http://localhost:8000/health — it should return
`{"status": "ok", "version": "0.4.0"}`.

### With Docker

```bash
docker compose up --build
# API at http://localhost:8000, Postgres (pgvector) at localhost:5432
```

By default the API still uses the local SQLite store. Set
`DATABASE_URL=postgresql://agentworks:agentworks@localhost:5432/agentworks`
in `.env` and restart to use pgvector instead. Ollama is expected on
the host (`host.docker.internal:11434`); pull the models on the host
first, or uncomment the `ollama` service in `docker-compose.yml` and
set `OLLAMA_BASE_URL=http://ollama:11434`.

## Try it

```bash
# 1. Ingest the sample documents (3 fictional company docs)
curl -X POST http://localhost:8000/ingest/sample

# 2. Ask a knowledge question — answer comes with citations
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" ^
  -d "{\"question\": \"What is the return window for unopened electronics?\"}"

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

Streaming, word by word, then a `done` event with sources:

```bash
curl -N -X POST http://localhost:8000/ask/stream -H "Content-Type: application/json" ^
  -d "{\"question\": \"What is the return window for unopened electronics?\"}"
```

On Windows PowerShell, use `Invoke-RestMethod` instead of `curl`, or
use the interactive docs at http://localhost:8000/docs.

## API

| Method and path | What it does |
|---|---|
| `GET /` | Service info and version |
| `GET /health` | Health check — answers even if the database or AI is down |
| `GET /docs` | Interactive API docs (FastAPI built-in) |
| `POST /ingest` | Ingest documents |
| `POST /ingest/sample` | Ingest the 3 sample documents |
| `GET /ingest/status` | Docs/chunks, embedding mode, whether Ollama is reachable |
| `POST /ask` | Ask one question; returns the answer, citations, tool calls, `session_id` (`CHAT-0001`, …) and `request_id` (`REQ-0001`, …) |
| `POST /ask/stream` | Same as `/ask`, streamed as server-sent events |
| `POST /chat` | Ask within a session (alias of `/ask` with session memory) |
| `GET /sessions` | List sessions |
| `GET /sessions/{session_id}` | History for one session |
| `GET /approvals` | List approval requests |
| `GET /approvals/{approval_id}` | One approval request |
| `POST /approvals/{approval_id}/approve` | Run the paused action (exactly once) |
| `POST /approvals/{approval_id}/reject` | Drop the paused action (runs nothing) |
| `GET /metrics`, `GET /stats` | Request counts, latency, LLM use, embedding modes, approval counts |

## Tests, evals and metrics

```bash
pytest -q
ruff check app tests evals
python evals/run_evals.py
```

- **Tests: 39 passing, 1 skipped.** 2 health, 6 RAG, 4 agent,
  5 approval-gate, 4 metrics, 5 eval-scoring, 6 mocked pgvector,
  4 streaming, 3 numbering — plus 1 live pgvector test, skipped
  unless `PGVECTOR_TEST_URL` is set. Tests use an in-memory vector
  store and the hash embedding, so they run with no Ollama, no Docker
  and no network.
- **Evals: 10/10** — 100% accuracy, 100% citation coverage, 100%
  refusal rate on the 10-case golden set in `evals/golden.json`
  (return windows, shipping, order lookup, duplicate-charge ticket,
  refund pausing for approval, support hours, damaged-item ticket,
  and one question with no evidence that must be refused).
  Run locally with `python evals/run_evals.py`; it writes
  `evals/report.json` and fails if accuracy or citation coverage
  drops below 80% or refusal rate below 100%.
- **Metrics:** every `/ask` and `/chat` run is logged to a local
  SQLite file (`data/metrics.db`, gitignored) with latency, whether
  the LLM was used, the embedding mode, retrieval scores and tool
  calls. With Ollama running locally there is no per-request cost
  beyond latency and LLM use.

## Configuration

All settings come from environment variables (see `.env.example`).
Never commit a real `.env`.

| Setting | Default | Notes |
|---|---|---|
| `APP_NAME` | `agentworks` | Service name in `/` and `/health` |
| `ENVIRONMENT` | `development` | |
| `LOG_LEVEL` | `INFO` | |
| `API_HOST`, `API_PORT` | `0.0.0.0`, `8000` | |
| `LLM_PROVIDER` | `ollama` | `ollama` \| `openai` \| `anthropic` |
| `LLM_MODEL` | `llama3.1:8b` | |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | |
| `EMBEDDING_MODE` | `auto` | `auto` \| `ollama` \| `hash` |
| `EMBEDDING_DIM` | `384` | 384 for hash, 768 for `nomic-embed-text`. Must match the embedder, and is the pgvector column width when `DATABASE_URL` is set. Change it before first ingest. |
| `VECTOR_STORE_PATH` | `data/vector_store.db` | |
| `TOP_K` | `4` | Passages retrieved per question |
| `METRICS_DB_PATH` | `data/metrics.db` | |
| `DATABASE_URL` | *(unset)* | Set to a Postgres URL to use the pgvector store |
| `REDIS_URL` | *(unset)* | Set to use Redis for session memory |

A missing LLM key does not stop the API from starting, and Ollama
needs no key at all.

## Project structure

```
agentworks/
├── app/                  # FastAPI app
│   ├── main.py           # app factory, routes, error handling
│   ├── core/             # config, logging, per-request metrics
│   ├── agent/            # LangGraph planner → retrieval → executor → reviewer
│   ├── rag/              # chunking, embeddings, SQLite + pgvector stores, ingestion, Ollama LLM
│   ├── tools/            # record lookup, tickets, email (sensitive tools flagged)
│   ├── memory/           # in-memory session history (Redis optional)
│   ├── approvals/        # human approval gate
│   └── api/              # health, ingest, ask, metrics, approvals endpoints
├── data/docs/            # 3 sample company documents (fictional, no real data)
├── evals/                # 10-case golden set + runner
├── frontend/             # React chat UI (Vite, port 3000 → proxies to :8000)
├── mobile/               # Expo React Native app (chat, approvals, sessions, metrics, voice)
├── tests/                # pytest suite
├── docs/
│   ├── architecture.md           # full architecture
│   ├── architecture-diagram-v2.png
│   ├── architecture-why-we-use-it.md
│   ├── user-manual.md            # for anyone using AgentWorks
│   ├── developer-manual.md       # for a developer continuing it
│   ├── deployment.md             # Render + Vercel route (not live yet)
│   └── demo-script.md            # the demo, step by step
├── Dockerfile
├── docker-compose.yml    # api + pgvector db
├── .env.example          # copy to .env; never commit a real .env
├── requirements.txt
└── pyproject.toml
```

## Docs

- **User Manual** — [docs/user-manual.md](docs/user-manual.md):
  using the web UI and the mobile app, asking questions, approvals,
  sessions, metrics, troubleshooting.
- **Developer Manual** — [docs/developer-manual.md](docs/developer-manual.md):
  setup, architecture, the LangGraph agent, the RAG flow, how to add
  a tool, the approval gate, memory, metrics, evals, the full API
  reference, CI and the contribution workflow.
- **Architecture** — [docs/architecture.md](docs/architecture.md)
  and [docs/architecture-why-we-use-it.md](docs/architecture-why-we-use-it.md).
- **Deployment** — [docs/deployment.md](docs/deployment.md).
- **Demo script** — [docs/demo-script.md](docs/demo-script.md).

## What it cannot do yet

- **No live deployment yet.** It runs on your own computer (or a
  phone connected to it). The deployment guide is written; no public
  URL exists.
- **No auth.** The API has no login and no per-user separation, and
  CORS is wide open (`allow_origins=["*"]`). Add auth and restrict
  CORS before any real deployment.
- **Streaming is word-by-word presentation**, not live LLM token
  streaming: the agent composes the full answer first, then sends it
  in word-sized chunks over `/ask/stream`.
- **CHAT-/REQ- counters are in-memory.** They restart from 0001 when
  the server restarts; old random session ids sent by a client are
  still accepted.
- **No real data.** The repo ships fictional documents, customers and
  orders only. Never put real customer data, real orders or real
  email credentials into a copy of it.

## Built in phases

- **Phase 1:** scaffold — FastAPI skeleton, health/docs, env config,
  logging, Docker + CI skeleton. Verified on a local PC.
- **Phase 2:** RAG with citations, LangGraph agent, tools, human
  approval gate, session memory. 17 tests. Verified on a local PC
  with Ollama.
- **Phase 3:** evals, logging/cost tracking, React chat UI,
  PostgreSQL + pgvector option, Docker/CI hardening. 32 tests.
- **Phase 4:** streaming answers, favicon, redesigned React UI,
  sequential CHAT-/REQ- numbers, deployment-ready packaging.
  39 tests, evals 10/10. Verified on a local PC with Ollama
  (embedding mode `ollama`, 3 sample docs).

The repo is named **`agentworks`** — lowercase, one word — everywhere:
this folder, the Python package, the service name in `/` and `/health`,
and the Docker image. The display title is "AgentWorks" only in prose.
