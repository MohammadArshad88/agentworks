# agentworks — architecture (Phase 3)

Repo name: `agentworks` (lowercase, everywhere).

## Request flow (what actually runs in Phase 3)

```
React UI (:3000, Vite proxy) ─┐
curl / /docs / frontend       ├→ FastAPI API → LangGraph agent
                                plan: retrieval only / lookup / ticket / sensitive?
                                retrieve: embed question → vector store → top-k passages
                                execute: lookup_order / lookup_customer / create_ticket / draft_email
                                         sensitive action → create approval, pause
                                review: Ollama draft from passages, or quoted passages
                             → approval gate if sensitive → answer with source citations
                             → session memory stores the turn
                             → metrics log records latency, LLM use, embedding mode,
                               retrieval scores, tool calls (GET /metrics)
```

## Layers

| # | Layer | Phase 3 | Later |
|---|---|---|---|
| 1 | Interface + API | FastAPI, `/`, `/health`, `/docs`, `/ask`, `/chat`, `/ingest`, `/sessions`, `/approvals`, `/metrics`, `/stats`; React chat UI in `frontend/` (chat, citations, approval buttons, sessions, metrics) | Streaming |
| 2 | Agent | LangGraph state machine: plan, retrieve, execute, review (`app/agent/graph.py`) | Retries, routing, multi-step planning |
| 3 | Knowledge (RAG) | Chunking (800 chars, 100 overlap), Ollama embeddings with hash fallback, SQLite vector store (default) or pgvector store behind `DATABASE_URL`, citations | — |
| 4 | Tools | Record lookup, ticket create, email draft; send / refund / delete flagged sensitive | More tools, typed schemas |
| 5 | Data | SQLite store at `data/vector_store.db` (gitignored); metrics log at `data/metrics.db`; in-memory sample records; session memory in-memory, Redis optional | PostgreSQL for records, Redis default |
| 6 | Operations | Structured logging, per-request metrics, 32 pytest tests, evals (10 golden cases, 100%), ruff, Dockerfile with healthcheck, compose wires api + pgvector db, CI runs lint + tests + evals + live pgvector test | Deployment |

## Phase 3 design decisions

- **Health endpoint is dependency-free.** It must answer even when the
  database, cache, or LLM is down, so it never touches them.
- **Config via environment only.** `pydantic-settings` reads `.env`;
  no secrets are defaulted in code. Ollama needs no key; a missing
  LLM key is not a startup failure.
- **RAG works without Ollama or Docker.** The local SQLite store and
  the hash embedding fallback mean the API starts and answers on a
  fresh machine. Ollama, when running, upgrades embeddings and answer
  drafting — it never gates the service. The hash embedding is a
  development fallback, not a production embedding model.
- **Answers are grounded or the agent says so.** The reviewer answers
  only from retrieved passages and tool results. With no relevant
  passage, it says it could not find anything instead of inventing
  an answer. Citations carry doc id, title, chunk id and score.
- **Sensitive actions never run without a human.** Send email, refund
  and delete create an approval request and pause. Approving executes
  the action exactly once; rejecting executes nothing; deciding a
  request twice is rejected (409).
- **Agent logic stays out of endpoints.** Routers only handle HTTP;
  the graph, RAG, tools, approvals and memory live in their own
  modules. Shared runtime state is in `app/state.py`, which tests
  reset to an in-memory store.
- **Vector store is pluggable, SQLite is the default.** Both stores
  implement `add_chunks` / `search` / `doc_count` / `chunk_count` /
  `list_docs`. `app/state.py:create_vector_store` picks pgvector when
  `DATABASE_URL` is set and falls back to SQLite with a warning when
  Postgres cannot be reached — Postgres is an option, never a
  requirement to start. `EMBEDDING_DIM` must match the embedder
  (384 hash, 768 `nomic-embed-text`); it is the pgvector column
  width, so it has to be set before the first ingest.
- **Metrics are local, not a service.** Each `/ask` / `/chat` run is
  timed in the router and recorded in a local SQLite file
  (`data/metrics.db`) plus a `request_log` stdout line — latency,
  LLM use, embedding mode, retrieval scores, tool calls, status.
  `GET /metrics` (alias `/stats`) summarises it with approval
  counts. Nothing leaves the machine.
- **Evals gate regressions.** `evals/golden.json` is 10 cases against
  the sample docs; `evals/run_evals.py` reports accuracy, citation
  coverage and refusal-on-no-evidence rate and exits non-zero below
  threshold (accuracy / coverage ≥ 0.80, refusal = 1.00). CI runs it.
- **The React UI adds no features the API lacks.** It renders what
  the API returns — answers, citations, tool calls, pending
  approvals, sessions, metrics — and calls the same endpoints the
  docs show. The Vite dev server proxies API paths to `:8000`.
- **Docker/CI are wired, not stubs that lie.** Compose starts the
  api and the pgvector db (health-gated), the Dockerfile copies the
  sample docs so `/ingest/sample` works in the container and adds a
  `/health` healthcheck, and CI runs lint + tests + evals plus a live
  pgvector round-trip test against a `pgvector/pgvector:pg16`
  service. Docker was not run in this VM (no Docker there); it still
  needs testing on a PC with Docker Desktop.

## What is still placeholder in Phase 3

- Redis session memory: optional via `REDIS_URL`; the default is
  in-memory and resets when the API restarts.
- Deployment / live demo: Phase 4.
- No streaming in the React UI yet; answers arrive as one response.

Full specification: the approved 29-page project document, pages 3–4
(architecture) and 16–21 (build stages 0–11).
