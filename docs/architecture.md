# agentworks — architecture (Phase 2)

Repo name: `agentworks` (lowercase, everywhere).

## Request flow (what actually runs in Phase 2)

```
User request → FastAPI API → LangGraph agent
                 plan: retrieval only / lookup / ticket / sensitive?
                 retrieve: embed question → SQLite vector store → top-k passages
                 execute: lookup_order / lookup_customer / create_ticket / draft_email
                          sensitive action → create approval, pause
                 review: Ollama draft from passages, or quoted passages
              → approval gate if sensitive → answer with source citations
              → session memory stores the turn
```

## Layers

| # | Layer | Phase 2 | Later |
|---|---|---|---|
| 1 | Interface + API | FastAPI, `/`, `/health`, `/docs`, `/ask`, `/chat`, `/ingest`, `/sessions`, `/approvals` | React chat UI, streaming |
| 2 | Agent | LangGraph state machine: plan, retrieve, execute, review (`app/agent/graph.py`) | Retries, routing, multi-step planning |
| 3 | Knowledge (RAG) | Chunking (800 chars, 100 overlap), Ollama embeddings with hash fallback, SQLite vector store, citations | PostgreSQL + pgvector as the live store |
| 4 | Tools | Record lookup, ticket create, email draft; send / refund / delete flagged sensitive | More tools, typed schemas |
| 5 | Data | SQLite store at `data/vector_store.db` (gitignored); in-memory sample records; session memory in-memory, Redis optional | PostgreSQL for records + vectors, Redis default |
| 6 | Operations | Structured logging, 17 pytest tests, ruff, Dockerfile, CI | Evals, cost tracking, deployment |

## Phase 2 design decisions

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
- **Docker/CI are skeletons, not stubs that lie.** The `db`/`redis`/
  `ollama` services are commented out and labelled as production
  options, so a reader can tell at a glance what is wired and what
  is not. Docker was not run in this VM; it still needs testing on
  a PC with Docker Desktop.

## What is still placeholder in Phase 2

- PostgreSQL + pgvector: documented in `docker-compose.yml`, not the
  live store. The SQLite store is the Phase 2 default.
- Redis session memory: optional via `REDIS_URL`; the default is
  in-memory and resets when the API restarts.
- React UI: Phase 3. The API and `/docs` are the Phase 2 interface.
- Evals / cost tracking / deployment / live demo: Phase 3–4.

Full specification: the approved 29-page project document, pages 3–4
(architecture) and 16–21 (build stages 0–11).
