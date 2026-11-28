# agentworks — architecture (Phase 1)

Repo name: `agentworks` (lowercase, everywhere).

## Request flow (target state)

```
User request → FastAPI API → LangGraph agent (planner → retrieval → executor → reviewer)
             → RAG (pgvector) + tools → approval gate if sensitive
             → answer with source citations
```

## Layers

| # | Layer | Phase 1 | Later |
|---|---|---|---|
| 1 | Interface + API | FastAPI, `/`, `/health`, `/docs` | React chat UI, streaming |
| 2 | Agent | — | LangGraph state machine |
| 3 | Knowledge (RAG) | — | Ingestion, chunking, embeddings, pgvector search |
| 4 | Tools | — | Ticket create/update, record lookup, email draft |
| 5 | Data | placeholders in `docker-compose.yml` | PostgreSQL + pgvector, Redis |
| 6 | Operations | Structured logging, pytest, Dockerfile, CI | Evals, cost tracking, deployment |

## Phase 1 design decisions

- **Health endpoint is dependency-free.** It must answer even when the
  database, cache, or LLM is down, so it never touches them.
- **Config via environment only.** `pydantic-settings` reads `.env`;
  no secrets are defaulted in code. Missing LLM keys are warnings, not
  startup failures, in Phase 1.
- **Errors never leak internals.** The global exception handler logs the
  stack trace server-side and returns a generic 500 to the client.
- **Agent logic stays out of endpoints.** Routers only handle HTTP;
  services/agent code (Phase 2) will live in their own modules.
- **Docker/CI are skeletons, not stubs that lie.** The `db`/`redis`
  services are commented out and labelled as Phase 2–3 placeholders,
  so a reader can tell at a glance what is wired and what is not.

Full specification: the approved 29-page project document, pages 3–4
(architecture) and 16–21 (build stages 0–11).
