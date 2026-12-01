# AgentWorks frontend (Phase 3)

Minimal React chat UI for the AgentWorks API. Vite + React, no extra
features beyond what the API already does.

## Run

```bash
# Terminal 1 — backend (repo root)
uvicorn app.main:app --port 8000

# Terminal 2 — frontend (this folder)
npm install
npm run dev
```

Open http://localhost:3000. The dev server proxies `/ask`, `/chat`,
`/ingest`, `/sessions`, `/approvals`, `/health`, `/metrics` and
`/stats` to `http://localhost:8000` (see `vite.config.js`).

## What it does

- Chat box: asks the agent, shows the answer with source citations
  (document, score) and the tools the agent ran.
- Pending approval: when an answer pauses for human approval (refund,
  send email, delete), the message shows Approve / Reject buttons
  that call the approvals API.
- Session list: past sessions from `GET /sessions`; click one to
  reload its history. “New chat” starts a fresh session.
- “Ingest sample docs” loads the three sample documents, so the chat
  has something to answer from.
- Metrics panel: request count, average latency, LLM runs, pending
  approvals from `GET /metrics`.

Production build: `npm run build` (output in `dist/`).
