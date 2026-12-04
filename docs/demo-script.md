# AgentWorks — Demo script (Phase 4)

*Created and published by Arshad Mohammad*

Run this after starting the backend and frontend (locally, or
against a deployed copy once one exists). It shows the whole
product in about two minutes: a grounded answer, a task, and a
sensitive action that waits for a human. All data is fictional.

## Setup

```bash
# Terminal 1 — backend
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend && npm install && npm run dev
# Open http://localhost:3000
```

Or use the API docs at http://localhost:8000/docs instead of the UI.

## 1. Health check

Open http://localhost:8000/health — expect:

```json
{"status": "ok", "service": "agentworks", "version": "0.4.0"}
```

## 2. Load the sample documents

In the UI, click **"Ingest sample docs"**. Or:

```bash
curl -X POST http://localhost:8000/ingest/sample
```

Expect 3 docs, 3 chunks. Check with `GET /ingest/status`:
`embedding_mode` should be `ollama` when Ollama is running,
`hash` when it is not.

## 3. The 60-day question (grounded answer + streaming)

In the UI, ask:

> What is the return window for unopened electronics?

Watch the answer appear **word by word** (streaming), then the
citation appears underneath. Expect:

- **Answer: 60 days** (unopened items; opened electronics are
  30 days — ask that too and compare)
- **Citation:** Returns and Refunds Policy

Or with curl (non-streaming):

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"What is the return window for unopened electronics?\"}"
```

Streaming, with curl (each `data:` line is one word-sized chunk,
the last one is the `done` event with sources):

```bash
curl -N -X POST http://localhost:8000/ask/stream \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"What is the return window for unopened electronics?\"}"
```

## 4. The Ava Patel ticket (the agent does a task)

Ask:

> Customer Ava Patel was charged twice for order ORD-1001, open a ticket for this

Expect: the agent looks up order ORD-1001 (wireless headphones,
$89.99, delivered), creates a ticket (for example `TKT-...`,
open, high priority), and says so — with the tool calls shown in
the UI. Note the numbers: the chat header shows the chat number
(for example `CHAT-0001`) and the answer shows its request number
(for example `REQ-0001`).

## 5. The refund approval flow (a human decides)

Ask:

> Refund order ORD-1001 for Ava Patel

Expect: the answer **pauses** — status `awaiting_approval`, with a
pending approval id (for example `APR-0001`). **No refund has run
yet.** In the UI, click **Approve** (or **Reject** — rejecting runs
nothing), or:

```bash
curl -X POST http://localhost:8000/approvals/APR-0001/approve
curl http://localhost:8000/approvals
```

Approving runs the refund exactly once; deciding the same request
a second time is refused (409).

## 6. Metrics

Open http://localhost:8000/metrics (or the Metrics panel in the
UI). Expect the request count to have gone up, with average
latency, LLM runs, and the embedding mode used.

## If something looks wrong

| Symptom | Likely cause |
|---|---|
| `/health` does not answer | Backend is not running, or on a different port |
| `embedding_mode: hash` | Ollama is not running at `OLLAMA_BASE_URL` — the API still works, answers are quoted passages |
| Answer has no citation | The question matched no document — rephrase it, or re-ingest the sample docs |
| Answer does not stream | The UI falls back to plain `/ask` automatically — check the browser console and that the backend is 0.4.0 |
| Favicon is the old/default one | Hard-refresh the tab (Ctrl+Shift+R) — browsers cache favicons aggressively |
