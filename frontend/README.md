# AgentWorks frontend (Phase 4)

Minimal React chat UI for the AgentWorks API. Vite + React, no extra
features beyond what the API already does. Phase 4 redesign: a
clean professional look — brand header with the AgentWorks logo,
a chat header showing the current chat number (for example
`CHAT-0001`) and an API status pill, suggestion chips on the empty
state, teal user bubbles and white assistant cards, sources as a
separate section, the request number (for example `REQ-0001`)
under each answer, and the metrics as a small grid.

## Run

```bash
# Terminal 1 — backend (repo root)
uvicorn app.main:app --port 8000

# Terminal 2 — frontend (this folder)
npm install
npm run dev
```

Open http://localhost:3000. The browser tab shows the teal AgentWorks favicon (`public/favicon.svg`). The dev server proxies `/ask`, `/ask/stream`, `/chat`,
`/ingest`, `/sessions`, `/approvals`, `/health`, `/metrics` and
`/stats` to `http://localhost:8000` (see `vite.config.js`).

## What it does

- Chat box: asks the agent, shows the answer **word by word as it streams** (`POST /ask/stream`), with source citations
  (document, score) and the tools the agent ran.
- If streaming fails, the chat falls back to plain `POST /ask` and shows the full answer at once.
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
