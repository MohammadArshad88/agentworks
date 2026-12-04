# AgentWorks — Deployment guide (Phase 4)

*Created and published by Arshad Mohammad*

**Status: deployment-ready, NOT live-deployed.** There is no public
URL yet, no hosting account has been created, and nothing in this
guide deploys anything by itself. It is the exact route to follow
when Mohammad says to go live.

## The route: Render (backend) + Vercel (frontend)

- **Backend (FastAPI) → Render**, as a Docker web service from this
  repo. Render builds the `Dockerfile` at the repo root.
- **Frontend (React/Vite) → Vercel**, from `frontend/` in this repo.
  Vercel runs `npm run build` and serves `frontend/dist/`.
- **Database (optional) → Render PostgreSQL** with the pgvector
  extension, only if the pgvector store is wanted. The default is
  still the local SQLite store — see "Vector store" below.
- **Ollama does NOT run on Render or Vercel.** Both are for the API
  and the web page only. The local Ollama path stays the default for
  running on a PC. For a hosted deployment, the LLM/embedding
  provider has to be decided first (a hosted model, or an Ollama
  server somewhere) — that decision is NOT made in Phase 4, and the
  hosted path is untested. Do not deploy publicly and expect Ollama
  answers until that is wired and tested.

## Before you deploy — read this first

1. **No auth yet.** The API has no login, no API key check, and no
   per-user separation. Anyone with the URL can ask questions, ingest
   documents, and approve refunds. **Add auth before any real
   deployment.**
2. **CORS is wide open** (`allow_origins=["*"]` in `app/main.py`).
   Before going live, restrict it to the exact Vercel frontend
   origin (for example `https://agentworks.vercel.app`) and set
   `allow_credentials=False`.
3. **Sample data only.** The repo ships three fictional documents and
   three fictional customers/orders. A public demo shows only that.
   Never put real customer data, real orders, or real email
   credentials into a deployed copy.
4. **No secrets in the repo.** Keys and passwords go in the hosting
   dashboard's environment variables only, never in code, never in
   `.env` committed to Git. `.env` is gitignored; `.env.example`
   holds placeholders only.

## Environment variables

### Render — backend service

| Variable | Value / notes |
|---|---|
| `ENVIRONMENT` | `production` |
| `LOG_LEVEL` | `INFO` |
| `LLM_PROVIDER` | `ollama` (local default; see the Ollama note above — a hosted deployment needs a hosted provider decision first) |
| `LLM_MODEL` | `llama3.1:8b` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` locally. On Render this host has no Ollama — see above. |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` |
| `EMBEDDING_DIM` | `768` when using `nomic-embed-text` via Ollama; `384` for the hash embedding fallback. **Set it before the first ingest** — it is the vector width, and changing it afterwards means re-ingesting. |
| `DATABASE_URL` | Leave unset to keep the SQLite store. Set to the Render Postgres URL (for example `postgresql://agentworks:<password>@<host>:5432/agentworks`) to use pgvector. If Postgres cannot be reached, the API logs a warning and falls back to SQLite instead of failing to start. |
| `REDIS_URL` | Leave unset (in-memory sessions). Optional: a Redis URL for sessions that survive a restart. |
| `TOP_K` | `4` (default) |
| `VECTOR_STORE_PATH` | `data/vector_store.db` (default; SQLite only) |
| `METRICS_DB_PATH` | `data/metrics.db` (default) |

Render settings: **Docker** runtime, root directory = repo root,
health check path `/health`, port `8000`. The Dockerfile runs as a
non-root user and already has a `/health` healthcheck.

### Vercel — frontend

- Root directory: `frontend/`
- Framework preset: **Vite**
- Build command: `npm run build`
- Output directory: `dist`
- No environment variables are needed for the default setup: the
  Vite dev proxy is for local work only. **For the deployed site,
  the frontend must be pointed at the Render backend URL** — the
  deployed build does not proxy `/ask` to `localhost:8000`. That
  wiring (an `EXPO_PUBLIC_API_URL`-style setting for the web UI, or
  a Vercel rewrite to the Render URL) is part of the go-live step
  and is NOT built in Phase 4. Do not assume the Vercel site talks
  to the Render API until that step is done and tested.

## Vector store

- **Default (SQLite):** no database service needed. The API writes
  `data/vector_store.db`. On Render's free tier the disk is
  ephemeral — ingested documents are lost on a restart/redeploy,
  so re-run `POST /ingest/sample` after each deploy (or use
  Postgres).
- **Postgres + pgvector:** create the Render Postgres service,
  enable the `vector` extension, set `DATABASE_URL` on the backend
  service, and re-ingest. The same code serves both stores; nothing
  else changes.

## Go-live checklist (do this in order, when Mohammad says go)

1. Decide the hosted LLM/embedding provider (Ollama cannot run on
   Render/Vercel as documented above).
2. Add auth to the API and restrict CORS to the Vercel origin.
3. Create the Render backend service (Docker, `/health`, port 8000)
   with the env vars above; create Render Postgres only if pgvector
   is wanted.
4. Create the Vercel project from `frontend/` and point it at the
   Render backend URL.
5. Deploy, then run the demo script (`docs/demo-script.md`) against
   the public URLs: `/health`, ingest sample, the 60-day question,
   the Ava Patel ticket, the refund approval flow, and the streaming
   endpoint.
6. Only then consider the final README polish and the push to
   `main` — both are still deferred, not part of Phase 4.

## Local Docker (unchanged, still the way to test the image)

```bash
docker compose up --build
# API at http://localhost:8000, Postgres (pgvector) at localhost:5432
```

Docker was not run in this VM (no Docker there); it still needs
testing on a PC with Docker Desktop. Note the API container runs as
a non-root user — if it cannot write `data/`, check the permissions
on the mounted `./data` folder.
