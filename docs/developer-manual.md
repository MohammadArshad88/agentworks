# AgentWorks — Developer Manual

*Created and published by Arshad Mohammad*

**Version:** Phase 4 (in review) · **For:** a developer who wants to continue, improve, or maintain AgentWorks.

## 1. What this project is

AgentWorks is a production-style AI agent in Python (FastAPI + LangGraph) with a React chat UI and a React Native mobile app. It answers questions from company documents via RAG with source citations, and completes multi-step tasks through tools, with a human approval gate for sensitive actions.

- **Repository name:** `agentworks` — lowercase, one word, everywhere (folder, Python package name in `pyproject.toml`, service name returned by `/` and `/health`, Docker image, CI workflow). The display title "AgentWorks" is used only in prose.
- **Status:** Phase 4 is built and in review. Phase 1 (scaffold), Phase 2 (RAG + LangGraph agent + approval gate), Phase 3 (evals, metrics, React UI, pgvector option) and Phase 4 (streaming, favicon, redesigned UI, CHAT-/REQ- numbers, deployment-ready) are done. **Not live-deployed yet**, and the final README polish is still deferred.
- **LLM:** Ollama running locally by default — free, no API key. The project works without Ollama (hash-embedding fallback + extractive answers) and never fails to start because an LLM is missing.
- **Data:** fictional sample data only. No real customers, orders, payments, or emails.

Related documents:

- User manual (how to use it): `docs/user-manual.md`
- Architecture (full text): `docs/architecture.md`
- Architecture (picture diagram): `docs/architecture-diagram-v2.png`
- Architecture (why each part is used): `docs/architecture-why-we-use-it.md`
- Project specification and build plan: the approved 29-page project document

## 2. Quick start

### 2.1 Prerequisites

- **Python 3.11+** (3.12 used here), **Git**
- **Node.js 18+ and npm** — only for the `frontend/` React UI or the `mobile/` app
- **Docker Desktop** — only for the Docker path (see §2.4)
- **Ollama** — optional, recommended (see §2.3)

### 2.2 Backend (Python)

```bash
git clone -b beta-version https://github.com/MohammadArshad88/agentworks.git
cd agentworks
copy .env.example .env        # Windows; on macOS/Linux: cp .env.example .env
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Then open:

- API root: `http://localhost:8000` → `{"service": "agentworks", ...}`
- Health: `http://localhost:8000/health` → `{"status": "ok", ...}`
- Interactive API docs (OpenAPI): `http://localhost:8000/docs`

### 2.3 Ollama (optional, recommended)

Without Ollama the API still starts and answers, using a deterministic hash embedding and answers quoted from the retrieved passages. With Ollama running, it uses real embeddings and drafts answers with the local model.

```bash
ollama pull llama3.1:8b
ollama pull nomic-embed-text
```

Ollama listens on `http://localhost:11434` by default. Check it in the API: `GET /ingest/status` reports `ollama_reachable` and the active `embedding_mode` (`ollama` or `hash`).

Inside Docker, Ollama is expected on the host (`http://host.docker.internal:11434`); pull the models on the host first, or uncomment the `ollama` service in `docker-compose.yml` and set `OLLAMA_BASE_URL=http://ollama:11434`.

### 2.4 Docker

```bash
docker compose up --build
# API at http://localhost:8000 — same endpoints as the local run
# Postgres (pgvector) at localhost:5432
```

Compose starts two services: `api` (health-gated, sample docs copied in so `/ingest/sample` works in the container) and `db` (`pgvector/pgvector:pg16`). By default the API still uses the local SQLite store — set `DATABASE_URL=postgresql://agentworks:agentworks@localhost:5432/agentworks` in `.env` and restart to use pgvector instead. If Postgres cannot be reached, the API logs a warning and falls back to SQLite rather than failing to start.

> Docker was not run in this VM (no Docker there); it still needs testing on a PC with Docker Desktop.

The React frontend is **not** in compose — run it separately (see §2.5).

### 2.5 Frontend (React chat UI)

```bash
# Terminal 1 — backend on :8000 (see §2.2)
# Terminal 2 — frontend
cd frontend
npm install
npm run dev
# Open http://localhost:3000
```

The Vite dev server proxies `/ask`, `/chat`, `/ingest`, `/sessions`, `/approvals`, `/health`, `/metrics` and `/stats` to `http://localhost:8000` (see `frontend/vite.config.js`). Production build: `npm run build` (output in `frontend/dist/`).

### 2.6 Mobile app (Expo / React Native)

```bash
cd agentworks/mobile
npm install
npx expo start --web      # laptop, usually http://localhost:8081
npx expo start            # physical phone via Expo Go (same Wi-Fi as the PC)
npx expo start --android  # Android emulator
```

The app talks to the same FastAPI backend. The API address depends on where it runs: `http://localhost:8000` on laptop web / iOS simulator, `http://10.0.2.2:8000` on an Android emulator, and `http://<PC LAN IP>:8000` on a physical phone (set on the Settings tab; it wins over `.env`). Full details, including voice and the "Hey Muse" wake-word prototype, are in `mobile/README.md`. **Voice needs a development build** (`npx expo run:android` / `npx expo run:ios`); Expo Go does not include the speech module.

## 3. Configuration

All settings come from environment variables, read by `pydantic-settings` in `app/core/config.py` from `.env`. **No secrets are defaulted in code.** Copy `.env.example` to `.env` and edit it; **never commit a real `.env`** (it is gitignored).

| Setting | Default | Notes |
|---|---|---|
| `APP_NAME` | `agentworks` | Service name |
| `ENVIRONMENT` | `development` | `reload` is on only in development |
| `LOG_LEVEL` | `INFO` | |
| `API_HOST` / `API_PORT` | `0.0.0.0` / `8000` | |
| `LLM_PROVIDER` | `ollama` | `ollama` \| `openai` \| `anthropic` — only Ollama is wired to a working local path; OpenAI/Anthropic keys are accepted as settings but there is no tested hosted-LLM path yet |
| `LLM_MODEL` | `llama3.1:8b` | Ollama chat model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | (empty) | Not required to start; Ollama needs no key |
| `EMBEDDING_MODE` | `auto` | `auto` \| `ollama` \| `hash` |
| `EMBEDDING_DIM` | `384` | **Must match the embedder: 384 for the hash embedding, 768 for `nomic-embed-text`.** It is also the pgvector column width, so set it **before the first ingest** when using pgvector |
| `VECTOR_STORE_PATH` | `data/vector_store.db` | SQLite file (gitignored) |
| `DATA_DOCS_DIR` | `data/docs` | Sample documents directory |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `100` | Characters |
| `TOP_K` | `4` | Passages retrieved per question |
| `DATABASE_URL` | (empty) | Set to a Postgres URL to use the pgvector store; unset keeps SQLite |
| `REDIS_URL` | (empty) | Set to use Redis for session memory; unset keeps in-memory sessions |
| `METRICS_DB_PATH` | `data/metrics.db` | Local SQLite metrics log (gitignored) |

## 4. Project / directory structure

```
agentworks/
├── app/                  # FastAPI app
│   ├── main.py           # app factory, routes, CORS, global error handler
│   ├── __init__.py       # __version__
│   ├── state.py          # shared runtime singletons (stores, embedder)
│   ├── core/
│   │   ├── config.py     # settings from env vars (pydantic-settings)
│   │   ├── logging.py    # structured logging setup
│   │   └── metrics.py    # per-request log (SQLite) + summary
│   ├── agent/
│   │   └── graph.py      # LangGraph planner → retrieval → executor → reviewer
│   ├── rag/              # chunking, embeddings, SQLite + pgvector stores, ingestion, Ollama LLM
│   │   ├── chunking.py   # chunk_text()
│   │   ├── embeddings.py # Embedder (Ollama first, hash fallback)
│   │   ├── ingest.py     # ingest_text(), ingest_directory()
│   │   ├── llm.py        # ollama_chat(), ollama_reachable()
│   │   ├── store.py      # SQLite VectorStore
│   │   └── pgvector_store.py  # PgVectorStore (same interface)
│   ├── tools/
│   │   └── records.py    # record tools + TOOLS registry (sensitive flags)
│   ├── memory/
│   │   └── sessions.py   # SessionStore (in-memory, Redis optional)
│   ├── approvals/
│   │   └── store.py      # ApprovalStore (in-memory approval gate)
│   └── api/              # routers — HTTP only, no agent logic here
│       ├── health.py     # GET /health
│       ├── ingest.py     # POST /ingest, POST /ingest/sample, GET /ingest/status
│       ├── ask.py        # POST /ask, POST /chat, GET /sessions[/{id}]
│       ├── metrics.py    # GET /metrics, GET /stats
│       └── approvals.py  # GET /approvals[/{id}], POST /approvals/{id}/approve|reject
├── data/
│   ├── docs/             # 3 sample company documents (fictional, no real data)
│   ├── vector_store.db   # SQLite store (gitignored, created at runtime)
│   └── metrics.db        # metrics log (gitignored, created at runtime)
├── evals/                # golden test set + runner + report
│   ├── golden.json       # 10 cases
│   ├── run_evals.py      # accuracy / citation coverage / refusal rate
│   ├── report.json       # last run's report (regenerated)
│   └── README.md
├── frontend/             # React chat UI (Vite, port 3000 → proxies to :8000)
│   ├── src/App.jsx       # chat, citations, approval buttons, sessions, metrics
│   └── vite.config.js    # dev server + API proxy
├── mobile/               # Expo / React Native + TypeScript app (see mobile/README.md)
├── tests/                # pytest suite (see §9)
├── docs/
│   ├── architecture.md
│   ├── architecture-diagram.png        # v1 (text-heavy)
│   ├── architecture-diagram-v2.png     # v2 (picture-first)
│   ├── architecture-diagram-notes.md
│   ├── architecture-why-we-use-it.md
│   ├── user-manual.md
│   └── developer-manual.md             # this file
├── Dockerfile
├── docker-compose.yml    # api + pgvector db; redis + ollama services commented out
├── .env.example          # copy to .env; never commit a real .env
├── requirements.txt
├── pyproject.toml
└── .github/workflows/ci.yml
```

## 5. Architecture

![Architecture diagram](architecture-diagram-v2.png)

See also `docs/architecture.md` (full text) and `docs/architecture-why-we-use-it.md` (why each part is used).

### 5.1 Request flow

```
React UI (:3000, Vite proxy) ─┐
curl / /docs / frontend       ├→ FastAPI API → LangGraph agent
                                plan → retrieve → execute → review
                             → approval gate if sensitive → answer with source citations
                             → session memory stores the turn
                             → metrics log records latency, LLM use, embedding mode,
                               retrieval scores, tool calls (GET /metrics)
```

### 5.2 Layers

| # | Layer | Phase 4 state | Later |
|---|---|---|---|
| 1 | Interface + API | FastAPI: `/`, `/health`, `/docs`, `/ask`, `/ask/stream` (SSE), `/chat`, `/ingest`, `/sessions`, `/approvals`, `/metrics`, `/stats`; React chat UI in `frontend/` (redesigned in Phase 4: header + status pill, suggestion chips, streaming display, CHAT-/REQ- numbers, metrics grid) | Live LLM token streaming |
| 2 | Agent | LangGraph state machine: plan, retrieve, execute, review (`app/agent/graph.py`) | Retries, routing, multi-step planning |
| 3 | Knowledge (RAG) | Chunking (800 chars, 100 overlap), Ollama embeddings with hash fallback, SQLite vector store (default) or pgvector behind `DATABASE_URL`, citations | — |
| 4 | Tools | Record lookup, ticket create, email draft; send / refund / delete flagged sensitive | More tools, typed schemas |
| 5 | Data | SQLite store at `data/vector_store.db` (gitignored); metrics log at `data/metrics.db`; in-memory sample records; session memory in-memory, Redis optional | PostgreSQL for records, Redis default |
| 6 | Operations | Structured logging, per-request metrics, 39 pytest tests, evals (10 golden cases, 100%), ruff, non-root Dockerfile with healthcheck + `.dockerignore`, compose wires api + pgvector db with restart policies, CI runs lint + tests + evals + live pgvector test, deployment guide + demo script (Render + Vercel route) | Live deployment, auth |

### 5.3 Design decisions (the ones that matter most)

- **Health endpoint is dependency-free.** `GET /health` never touches the database, cache, or LLM, so it answers even when they are down.
- **Config via environment only.** No secrets are defaulted in code. Ollama needs no key; a missing LLM key is not a startup failure.
- **RAG works without Ollama or Docker.** The SQLite store and the hash embedding fallback mean the API starts and answers on a fresh machine. Ollama upgrades embeddings and answer drafting — it never gates the service. The hash embedding is a development fallback, not a production embedding model.
- **Answers are grounded or the agent says so.** The reviewer answers only from retrieved passages and tool results. With no relevant passage, it says it could not find anything instead of inventing an answer. Citations carry doc id, title, chunk id and score.
- **Sensitive actions never run without a human.** Send email, refund and delete create an approval request and pause. Approving executes the action exactly once; rejecting executes nothing; deciding a request twice is rejected (HTTP 409).
- **Agent logic stays out of endpoints.** Routers only handle HTTP; the graph, RAG, tools, approvals and memory live in their own modules. Shared runtime state is in `app/state.py`, which tests reset to an in-memory store via `reset_state()`.
- **Vector store is pluggable, SQLite is the default.** Both stores implement `add_chunks` / `search` / `doc_count` / `chunk_count` / `list_docs`. `app/state.py:create_vector_store` picks pgvector when `DATABASE_URL` is set and falls back to SQLite with a warning when Postgres cannot be reached.
- **Metrics are local, not a service.** Each `/ask` / `/chat` run is timed in the router and recorded in a local SQLite file plus a `request_log` stdout line. Nothing leaves the machine.
- **Evals gate regressions.** `evals/golden.json` is 10 cases against the sample docs; the runner exits non-zero below threshold (accuracy / citation coverage ≥ 0.80, refusal = 1.00). CI runs it.
- **The React UI adds no features the API lacks.** It renders what the API returns and calls the same endpoints.
- **No authentication in Phase 4 either.** The API is a local demo backend with no auth and sample data only. CORS is wide open (`allow_origins=["*"]`) so the Expo web build can call it. **Restrict CORS and add auth before any real deployment.**

## 6. How the LangGraph agent works

The agent is in `app/agent/graph.py` — an explicit LangGraph state machine, not a prompt chain. The state (`AgentState`) carries: `question`, `session_id`, `plan`, `sources`, `tool_calls`, `pending_approval_id`, `answer`, `status`, `llm_used`.

```
START → plan → retrieve → execute → review → END
```

### 6.1 Plan (`plan_node`)

Decides what the request needs, by **keyword rules on the question text** (there is no LLM planner):

- always starts with `retrieve`
- contains "ticket" or "open a" → `create_ticket`
- contains "order", "charged" or "customer" → `lookup_record`
- contains "send" + "email" → `send_email`
- contains "refund" → `refund_order`
- contains "delete" → `delete_record`

### 6.2 Retrieve (`retrieve_node`)

Embeds the question with the active embedder (`app/state.py:get_embedder()`), searches the vector store for the top-k passages (`TOP_K`, default 4), and **drops any source with a score ≤ 0.05** — the hash embedding scores on word overlap, so near-zero matches are dropped to stop an unrelated question citing a random passage.

### 6.3 Execute (`execute_node`)

Runs the plan's non-sensitive tools and **pauses** sensitive ones:

- **Lookup:** finds the customer (by `CUST-` id in the question, or by name) and/or the order (by `ORD-` id) and calls `lookup_order` / `lookup_customer`.
- **Ticket:** `create_ticket(customer_id, subject, priority)` — priority is `high` when the question contains "priority" or "charged", otherwise `normal`; if no customer was found it defaults to `CUST-101`.
- **Sensitive actions — never executed here.** For `send_email` it first drafts the email (`draft_email`), then creates an approval request; for `refund_order` it defaults to `ORD-1001` when no order was found in the question; for `delete_record` the payload's `record_id` is the question text. The run's status becomes `awaiting_approval` and the approval id is returned as `pending_approval_id`.

### 6.4 Review (`review_node`)

- **If an approval is pending:** the answer is the extractive answer (see below) plus a notice that approval `APR-XXXX` is waiting, with `llm_used: false`.
- **Otherwise, if the LLM provider is Ollama and sources were retrieved:** Ollama drafts the answer from the top 3 passages, with the system instruction "Answer only from the passages below. If they do not answer the question, say you could not find it. Cite the document title for each fact." (`app/rag/llm.py:ollama_chat`, 15s timeout; returns `None` on any failure.)
- **Otherwise (no Ollama, or no sources):** the extractive answer — quoted passages (first 300 chars of each source, with title) plus one line per tool result (order status, customer plan, ticket created, email drafted).
- **If nothing was found at all:** `"I couldn't find anything relevant in the company documents for that question, so I won't guess. Try rephrasing it, or ingest the document that covers it first."`

`run_agent(question, session_id)` runs the graph and records the turn in session memory (`app/memory/sessions.py`): the user question and the assistant answer (with status and sources). It returns `answer`, `status`, `plan`, `sources`, `tool_calls`, `pending_approval_id`, `llm_used`, `session_id`.

## 7. RAG flow

### 7.1 Chunking (`app/rag/chunking.py`)

`chunk_text(text, chunk_size=800, chunk_overlap=100)` splits plain text / Markdown on blank lines first, so a chunk usually stays on one topic; headings start a new paragraph and are carried into the chunk text so retrieval keeps its context. A paragraph still longer than the chunk size is hard-split with the same overlap. Empty text returns no chunks.

### 7.2 Embeddings (`app/rag/embeddings.py`)

`Embedder` prefers Ollama (`/api/embeddings`, model `nomic-embed-text`, 768 dimensions). If Ollama is not configured or not reachable, it falls back to a **deterministic hash embedding**: each token (lowercased, stopwords removed) is hashed with SHA-256 into a fixed-size vector (384 dimensions by default), L2-normalised. Documents sharing words score higher than unrelated ones, so retrieval, citations and the agent keep working with no external service. The hash embedding is a development fallback, not a production embedding model. The active mode is reported by `GET /ingest/status` as `embedding_mode`.

### 7.3 Stores (`app/rag/store.py`, `app/rag/pgvector_store.py`)

Both stores implement the same interface: `add_chunks(doc_id, title, chunks, embeddings)`, `search(vector, top_k)`, `doc_count()`, `chunk_count()`, `list_docs()`.

- **SQLite (default):** a local file at `VECTOR_STORE_PATH` (`data/vector_store.db`). No server to install.
- **pgvector (option):** one `chunks` table with a `vector(dim)` column, ranked with pgvector cosine distance (`<=>`). Selected in `app/state.py:create_vector_store` when `DATABASE_URL` is set; if Postgres cannot be reached (or `psycopg` is not installed) it falls back to SQLite with a warning and the API still runs.

### 7.4 Ingestion (`app/rag/ingest.py`, `app/api/ingest.py`)

- `POST /ingest` — one document: `{doc_id?, title?, text}`. `doc_id` defaults to `doc-<8 hex>`. Returns `{doc_id, title, chunks, embedding_mode}`.
- `POST /ingest/sample` — ingests every `.md` / `.txt` file in `DATA_DOCS_DIR` (non-recursive), using the filename stem as the doc id. Returns per-document results plus `total_docs`, `total_chunks`, `embedding_mode`.
- `GET /ingest/status` — docs, chunks, document list, `embedding_mode`, `ollama_reachable`, `ollama_model`, `vector_store`, `vector_store_type`.

**To add a new document:** drop a `.md` or `.txt` file into `data/docs/` and call `POST /ingest/sample`, or `POST /ingest` with the text directly. If you are using pgvector, set `EMBEDDING_DIM` to match the embedder **before the first ingest** — changing it afterwards requires re-ingesting into a fresh store.

### 7.5 Sample data

`data/docs/` holds three fictional documents: `getting-started.md` (support hours Mon–Fri 9am–6pm, tickets, email follow-ups), `returns-policy.md` (30 days opened / 60 days unopened, refunds in 5–10 business days), `shipping-policy.md` (standard 3–5 days, express 1–2 days for $12, same-day shipping for orders before 2pm, damaged/missing items).

`app/tools/records.py` holds the in-memory sample records: customers Ava Patel (CUST-101, Pro), Liam Chen (CUST-102, Free), Maya Rao (CUST-103, Pro); orders ORD-1001 (Wireless headphones, $89.99, delivered, charged twice), ORD-1002 (USB-C hub, $34.50, shipped), ORD-1003 (Mechanical keyboard, $129.00, delivered).

## 8. Tools and the approval gate

### 8.1 Tool registry (`app/tools/records.py`)

The agent only ever calls tools through the `TOOLS` registry — never by inventing an action. Each entry is `(function, sensitive, description)`:

| Tool | Sensitive | What it does |
|---|---|---|
| `lookup_customer` | No | Look up a customer by id |
| `lookup_order` | No | Look up an order by id |
| `create_ticket` | No | Create a support ticket (`TKT-0001`…; status `open`) — it only records a request |
| `draft_email` | No | Draft an email; does **not** send it |
| `send_email` | **Yes** | Sends an email (recorded in `SENT_EMAILS` in memory) — only after approval |
| `refund_order` | **Yes** | Sets the order status to `refunded` — only after approval; raises `ValueError` for an unknown order |
| `delete_record` | **Yes** | Deletes a ticket by ticket id from the in-memory ticket list — only after approval; raises `ValueError` for an unknown record |

`is_sensitive(tool_name)` returns the flag for a tool name.

### 8.2 How to add a new tool

1. Write the function in `app/tools/records.py` (or a new module under `app/tools/`). Keep it to one small job, with typed arguments, and decide up front whether it is sensitive: if it changes anything outside the system (sends, charges, deletes), mark it sensitive.
2. Add it to the `TOOLS` registry as `(function, sensitive, description)`.
3. If it is sensitive, add its executor to `_EXECUTORS` in `app/approvals/store.py` — that is the only place the action actually runs, and only after an approval.
4. Teach the planner about it in `plan_node` (`app/agent/graph.py`) — add the keyword rule that puts it in the plan — and handle it in `execute_node`.
5. Add tests in `tests/` (a non-sensitive tool should run immediately; a sensitive one must pause for approval and must not run before approval).
6. Re-run the full check: `ruff check app tests evals && pytest -q && python evals/run_evals.py` — and add a case to `evals/golden.json` if the tool changes an answer users will see.

### 8.3 Approval gate (`app/approvals/store.py`, `app/api/approvals.py`)

`ApprovalStore` is in-memory: requests are numbered `APR-0001`, `APR-0002`, … and hold `action`, `payload`, `session_id`, `question`, `status` (`pending` / `approved` / `rejected`), `result`, `created_at`, `decided_at`. **Pending approvals do not survive a backend restart.**

- `POST /approvals/{id}/approve` — executes the action via `_EXECUTORS` exactly once. If the executor raises, the request is marked `rejected` with the error in `result`.
- `POST /approvals/{id}/reject` — executes nothing.
- `GET /approvals` — pending requests only. `GET /approvals/{id}` — one request.
- Deciding a request that is not pending returns **HTTP 409** (`approval already <status>`); an unknown id returns **404**.

## 9. Session memory, metrics, evals, tests

### 9.1 Session memory (`app/memory/sessions.py`)

`SessionStore` keeps per-session turn history. Default backend is **in-memory** (lost on restart). If `REDIS_URL` is set and the `redis` package is installed, sessions are stored in Redis under keys `agentworks:session:<id>` (same API); if Redis is unreachable it logs a warning and falls back to memory rather than failing a request. `GET /sessions` lists session ids, `GET /sessions/{id}` returns the history. A session id is auto-generated (`session-<8 hex>`) when `/ask` or `/chat` is called without one. `/chat` is an alias for `/ask` — same agent run, same response shape.

### 9.2 Metrics (`app/core/metrics.py`, `app/api/metrics.py`)

Every `/ask` / `/chat` run is timed in the router and recorded in a local SQLite file (`METRICS_DB_PATH`, default `data/metrics.db`) plus a `request_log` stdout line: endpoint, question, latency (ms), `llm_used`, `embedding_mode`, retrieval scores, tool calls, status. `GET /metrics` (alias `GET /stats`) returns the summary — request counts, average latency, LLM runs, embedding modes, approval totals (pending/approved/rejected/total), and the 10 most recent requests. It is read-only and touches neither the LLM nor the vector store.

### 9.3 Evals (`evals/`)

`evals/golden.json` is 10 cases against the sample documents: return windows (30d opened / 60d unopened), standard and express shipping, order lookup, duplicate-charge ticket, refund pausing for approval, support hours, a damaged-item ticket, and one question with no evidence in the docs (must be refused, not answered). `evals/run_evals.py` runs the set through `POST /ask` (using the hash embedding and no Ollama, so it runs in CI and on a fresh machine) and writes `evals/report.json`, reporting:

- **Accuracy** — share of cases whose answer contains every expected substring (and, where set, the expected status and tools).
- **Citation coverage** — share of cases with an expected document whose sources cite that document.
- **Refusal rate** — share of no-evidence cases where the agent says it could not find anything.

Thresholds (CI gates on these): accuracy ≥ 0.80, citation coverage ≥ 0.80, refusal rate = 1.00. The runner exits non-zero when a threshold is missed. Latest run: **100% on all three**. To add a case, add an entry to `golden.json` with `id`, `question`, `expected_doc` (or `null`), `expected_substrings`, `expected_tools`, and `expected_status` / `refusal` where they apply, then re-run the runner.

### 9.4 Tests

```bash
pytest -q
ruff check app tests evals
python evals/run_evals.py
```

39 pytest tests, all passing in Phase 4: 2 health smoke tests, 6 RAG tests (chunking, ingestion, retrieval/citations, no-relevant-doc), 4 agent tests (happy path, order lookup + ticket, session memory, `/chat` alias), 5 approval-gate tests (blocked without approval, runs after approval, reject runs nothing, refund, 404), 4 metrics tests (`/metrics`, `/stats`, approval counts, store summary), 5 eval-scoring tests, 6 mocked pgvector tests (SQL, fallback to SQLite, missing psycopg), 4 streaming tests (`/ask/stream` chunks + `done` event, refund still pauses, session recorded, `/ask` unchanged), 3 numbering tests (sequential CHAT-/REQ- numbers, old session id kept), plus 1 live pgvector test that is **skipped unless `PGVECTOR_TEST_URL` is set**. Tests use an in-memory vector store and the hash embedding, so they run with no Ollama, no Docker, and no network. Tests reset shared state with `app/state.py:reset_state(vector_store_path=":memory:")` so they never touch the on-disk database.

## 10. API reference

Base URL: `http://localhost:8000` (or the host/port in `.env`). Interactive docs: `GET /docs`. All responses are JSON. There is **no authentication** in Phase 4.

| Method & path | Purpose | Request / response |
|---|---|---|
| `GET /` | Service info | Returns `service`, `version`, `environment`, `docs`, `health` |
| `GET /health` | Health check | `{"status": "ok", ...}` — dependency-free, answers even when the DB/LLM are down |
| `GET /docs` | Interactive OpenAPI docs | Try every endpoint in the browser |
| `POST /ask` | Ask one question | Body `{"question": "...", "session_id": "...?"}` → `answer`, `status`, `plan`, `sources` (doc id, title, chunk id, score), `tool_calls`, `pending_approval_id`, `llm_used`, `session_id`, `request_id` (for example `REQ-0001`) |
| `POST /chat` | Alias for `/ask` | Same request and response shape |
| `POST /ask/stream` | Ask with a streamed answer (SSE) | Same request body. Events: `{"type": "chunk", "text": "..."}` word-sized pieces, then one `{"type": "done", "status": ..., "sources": [...], "tool_calls": [...], "pending_approval_id": ..., "llm_used": ..., "session_id": ..., "request_id": ...}`. The answer is composed first, then streamed — not live token streaming. |
| `GET /sessions` | List session ids | `{"sessions": [...], "backend": "memory" \| "redis"}` |
| `GET /sessions/{session_id}` | One session's history | `{"session_id": "...", "history": [...]}` |
| `POST /ingest` | Ingest one document | Body `{"doc_id"?, "title"?, "text"}` → `{doc_id, title, chunks, embedding_mode}` |
| `POST /ingest/sample` | Ingest the 3 sample docs | Returns per-document results, `total_docs`, `total_chunks`, `embedding_mode` |
| `GET /ingest/status` | Store status | `docs`, `chunks`, `documents`, `embedding_mode`, `ollama_reachable`, `ollama_model`, `vector_store`, `vector_store_type` |
| `GET /approvals` | Pending approvals | `{"pending": [...]}` |
| `GET /approvals/{approval_id}` | One approval request | Full request, or 404 |
| `POST /approvals/{approval_id}/approve` | Approve and execute once | The decided request, or 404 / 409 |
| `POST /approvals/{approval_id}/reject` | Reject; runs nothing | The decided request, or 404 / 409 |
| `GET /metrics` | Metrics summary | Request counts, avg latency, LLM runs, embedding modes, approval totals, recent 10 |
| `GET /stats` | Alias for `/metrics` | Same payload |

**Global error handling** (`app/main.py`): an unhandled exception is logged server-side and returns a generic `500 {"detail": "Internal server error. Check the server logs for the request."}` — stack traces and internal details are never leaked to the client.

**Common gotcha:** opening a POST endpoint (`/ingest/sample`, `/ask`) in a browser address bar returns "Method Not Allowed" — browsers only do GET. Use the chat UI, the mobile app, or `/docs`.

## 11. How to change the LLM / embeddings

- **Change the chat model:** set `LLM_MODEL` in `.env` (for example another Ollama model) and pull it with `ollama pull <model>`. The reviewer calls it through `app/rag/llm.py:ollama_chat` with a 15-second timeout; any failure returns `None` and the agent falls back to the extractive answer.
- **Change the embedding model:** set `OLLAMA_EMBEDDING_MODEL` in `.env` and set `EMBEDDING_DIM` to that model's dimension (768 for `nomic-embed-text`) **before the first ingest**. Then re-ingest the documents — existing stored vectors were made with the old model and will not match the new one.
- **Force the hash embedding:** set `EMBEDDING_MODE=hash`. Useful for deterministic tests and evals; the eval runner uses this path.
- **Switch to a hosted provider:** `LLM_PROVIDER` accepts `openai` / `anthropic` as settings and the keys are read from `.env`, but there is **no tested hosted-LLM path** — the reviewer only calls Ollama. Wiring a hosted provider means adding a client in `app/rag/llm.py`, keeping the same `None`-on-failure contract, and re-running evals (scores will differ with different embeddings).
- **Switch the vector store:** set `DATABASE_URL` to a Postgres URL (see §3). No code change is needed — both stores share one interface.

## 12. CI

`.github/workflows/ci.yml` runs on every push and pull request, on Python 3.12 (`ubuntu-latest`):

1. **test job:** install dependencies → `ruff check app tests evals` → `pytest -q` → `python evals/run_evals.py`
2. **pgvector job:** a `pgvector/pgvector:pg16` service (health-checked with `pg_isready`), then `pytest tests/test_pgvector_live.py -q` with `PGVECTOR_TEST_URL` set.

CI fails on a lint error, a test failure, or an eval threshold miss. Keep it green before asking for a review.

## 13. Contribution workflow

1. **Work on a branch, never directly on `main`.** Phase 1–3 work has gone through `beta-version` and `aw_dev`; `main` is only touched after a final review.
2. **Review before any push.** Nothing is pushed to GitHub until it has been reviewed and approved — that applies to code, docs, diagrams and manuals alike.
3. **Run the full check before asking for review:** `ruff check app tests evals && pytest -q && python evals/run_evals.py`. Add or update tests for behaviour you change, and add a golden case if an answer users see changes.
4. **No secrets in the repo.** API keys and real credentials go in your own local `.env` only — never in code, never in chat, never committed. `.env` is gitignored; `.env.example` holds placeholders only.
5. **No AI credit in the code or README.** The project, its code and its README appear as written by Arshad Mohammad — repo and commits under his name.
6. **Keep the docs honest.** If a feature is planned but not built (live deployment, auth, Redis as the default), label it **NOT YET BUILT** — do not present a placeholder as if it works. The same rule applies to the README, the manuals and the architecture diagram.
7. **Keep the layers separate.** Routers handle HTTP only; agent logic lives in `app/agent/`, RAG in `app/rag/`, tools in `app/tools/`, approvals in `app/approvals/`, memory in `app/memory/`. Shared runtime state goes through `app/state.py`.

## 14. What is NOT YET BUILT (after Phase 4)

- **Deployment / live demo** — Phase 4 made the project deployment-ready (docs/deployment.md, docs/demo-script.md), but no hosted environment exists and there is no public URL yet.
- **Live LLM token streaming** — `POST /ask/stream` streams the composed answer word by word; the Ollama client itself is still non-streaming, so the first chunk only arrives after the agent has finished.
- **Authentication / authorisation** — no login, no user accounts, no per-user data separation.
- **Redis as the default session store** — optional via `REDIS_URL` today; the commented-out `redis` service in `docker-compose.yml` is for Phase 4.
- **Retries, routing and multi-step planning in the agent** — the planner is keyword rules today.
- **Typed tool schemas** — tools are plain functions behind the `TOOLS` registry today.
- **PostgreSQL for the sample records** — records are in-memory in `app/tools/records.py` today; only the vector store has a Postgres option.

## 15. Troubleshooting (developer)

| Problem | Likely cause / fix |
|---|---|
| `/health` does not answer | Backend is not running, or on a different port. Start it with `uvicorn app.main:app --reload --port 8000` and check the terminal for errors. |
| `GET /ingest/status` shows `embedding_mode: hash` | Ollama is not running or not reachable at `OLLAMA_BASE_URL`. Start Ollama; the API still works, it just uses the fallback. |
| Answers cite the wrong document | Check `TOP_K` (default 4) and the score filter (sources ≤ 0.05 are dropped). With the hash embedding, retrieval is word-overlap based — rephrase, or run Ollama for real embeddings. |
| `EMBEDDING_DIM` mismatch / pgvector errors | `EMBEDDING_DIM` must match the embedder (384 hash, 768 `nomic-embed-text`) and be set **before the first ingest**. Drop the store / re-ingest after changing it. |
| Approval returns 409 | The request was already decided. Fetch it with `GET /approvals/{id}` to see its status. |
| Approval returns 404 | Wrong id, or the backend restarted (approvals are in-memory). |
| Sessions are empty after a restart | Expected — in-memory sessions by default. Set `REDIS_URL` for persistence. |
| Tests fail after a change | Run the failing test alone (`pytest tests/test_x.py -q -v`) and check whether shared state leaked — tests must use `reset_state(vector_store_path=":memory:")`. |
| Frontend cannot reach the API | Backend must be running on :8000 first; the Vite proxy forwards to `http://localhost:8000`. Check `frontend/vite.config.js`. |
| Mobile app cannot reach the API | Wrong API address for the platform (§2.6); phone and PC must be on the same Wi-Fi; PC firewall must allow port 8000. |
| Docker: API starts but uses SQLite | `DATABASE_URL` is not set in `.env` (compose passes it through as an empty default). Set it and restart. |
| Docker: Ollama not reachable in container | Ollama must run on the host; compose points at `host.docker.internal:11434`. On Linux that needs the `extra_hosts` entry already in the compose file. |
