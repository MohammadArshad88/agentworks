# AgentWorks — User Manual

*Created and published by Arshad Mohammad*

**Version:** Phase 4 (in review) · **For:** anyone who wants to *use* AgentWorks, no technical knowledge needed.

## 1. What AgentWorks is

AgentWorks is a chat assistant for a fictional company support desk. You type a question in plain English, and it answers from the company's own documents — and it shows you exactly which document each fact came from.

It can also **do** small jobs for you, such as looking up a customer or an order, and opening a support ticket.

Three rules shape everything it does:

1. **It only answers from what it can find.** If the documents do not cover your question, it says so instead of guessing.
2. **It shows its sources.** Every answer that comes from a document lists the document title (and, in the API, a score for how well the passage matched).
3. **It never does anything sensitive on its own.** Sending an email, giving a refund, or deleting a record always stops and waits for a human to approve or reject it first.

> **Important:** AgentWorks is a demo built on **fictional sample data** — three sample documents and three sample customers. There are no real customers, orders, or payments in it, and no real email is ever sent. Phase 4 is in review; there is **no live public website yet** — the project is deployment-ready (see the developer manual), but no hosting account has been created and no public URL exists. You run it on your own computer, or on a phone connected to that computer.

## 2. Before you start — what you need

- The AgentWorks backend running on a computer (your own PC or a colleague's). If you did not set it up yourself, ask the person who did to start it for you — the developer manual (`docs/developer-manual.md`) has the setup steps.
- To check the backend is running, open `http://localhost:8000/health` in a browser on that computer. It should show `{"status": "ok", ...}`.
- If you want the best answers, Ollama should be running on that computer too (the local AI). **It is optional:** without Ollama, AgentWorks still works — it answers by quoting the matching passages from the documents instead of drafting a new answer. It never refuses to start because Ollama is missing.

## 3. Opening AgentWorks

There are two ways to use it. Both talk to the same backend, so your questions, sessions and approvals are the same in both.

### 3.1 Web chat (on a computer)

1. Start the backend (see §2), then start the frontend:
   - Terminal 1: `uvicorn app.main:app --reload --port 8000`
   - Terminal 2: `cd frontend`, `npm install`, `npm run dev`
2. Open **http://localhost:3000** in your browser.
3. You will see a chat box, a session list, a metrics panel, and an **"Ingest sample docs"** button. The top of the chat shows the current chat number (for example **CHAT-0001**), and every answer has a request number underneath it (for example **REQ-0001**) — like an order number, so you can point to a specific chat or answer when talking about it.

### 3.2 Mobile app (on a phone)

The mobile app (Expo / React Native) has five tabs: **Chat, Approvals, Sessions, Metrics, Settings**.

1. Start the backend on your PC (see §2). The phone must be on the **same Wi-Fi** as the PC.
2. Open the app (Expo Go, or a development build).
3. **Set the API address first** — this is the step most people get wrong:
   - On a laptop (Expo web) or iOS simulator: `http://localhost:8000`
   - On an Android emulator: `http://10.0.2.2:8000`
   - On a **physical phone**: `http://<your PC's Wi-Fi address>:8000`, for example `http://192.168.1.42:8000`. (`localhost` on a phone means the phone itself, not your PC.) Find the PC's address with `ipconfig` on Windows or `ip addr` on macOS/Linux, and set it on the app's **Settings** tab.
4. If the app says "Could not reach the API", check the address first, then check the backend is running — open `http://<the same address>/health` in the phone's browser.

**Voice on the phone:** tap the **Mic** button, speak your question, and the answer is read aloud as well as shown on screen. Say **"approve"** or **"reject"** when an approval is waiting, or **"ingest sample docs"**. Voice needs a development build on Android/iOS — in Expo Go the mic button will tell you that. There is **no always-on listening**: nothing listens until you tap the mic. The "Hey Muse" wake word is a prototype and is not installed yet.

## 4. First step: load the sample documents

AgentWorks can only answer from documents it has been given. The three sample documents are:

| Document | What it covers |
|---|---|
| Getting Started Guide | Support hours (Mon–Fri, 9am–6pm), how to open a ticket, email follow-ups |
| Returns and Refunds Policy | Return windows (30 days opened electronics, 60 days unopened), refunds in 5–10 business days, when approval is needed |
| Shipping Policy | Standard shipping 3–5 business days, Express 1–2 business days for $12, orders before 2pm ship the same day, damaged/missing items |

To load them:

- **Web UI:** click **"Ingest sample docs"**.
- **Mobile app:** Settings tab → ingest sample docs.
- **Or, in the API docs** at `http://localhost:8000/docs`, use `POST /ingest/sample`.

Until you do this, most questions will get the "I couldn't find anything" answer (see §8).

## 5. Asking a question

Type your question in plain English in the chat box and send it. You do not need special wording.

**Example questions that work well** (all answered from the sample documents):

- "What is the return window for opened electronics?" → **30 days**
- "What is the return window for unopened items?" → **60 days**
- "How long does standard shipping take?" → **3 to 5 business days**
- "How much does express shipping cost and how fast is it?" → **$12, 1 to 2 business days**
- "When is support available?" → **Monday to Friday, 9am to 6pm**

### 5.1 How to read an answer

An answer has two parts:

1. **The answer itself** — written in plain words.
2. **Its sources (citations)** — the document(s) it came from, with a matching score. In the web UI each citation shows the document title and score; in the API each source also carries a document id and chunk id.

**Check the citations.** If the answer says "30 days" and cites the Returns and Refunds Policy, you can trust where it came from. If an answer has no citation, treat it carefully — it may have come from a tool result instead (see §6), or from a passage quoted directly.

> **Answers arrive word by word.** The chat now streams the answer as it arrives, and the sources and tool calls appear when it finishes. If streaming fails, the chat falls back to showing the full answer at once — either way you get the same answer. (The answer itself is composed first and then streamed in word-sized pieces; it is not live token-by-token output from the AI yet.)

### 5.2 Follow-up questions

AgentWorks remembers the conversation you are in (a **session**). You can ask a follow-up such as "and what about the second one?" and it will have the earlier turns in mind. To start a fresh conversation, start a **New chat** (web UI) or a new session — old sessions stay in the session list and can be opened again.

Note: sessions live in the backend's memory by default. **If the backend restarts, past sessions are gone.** That is normal for Phase 4. The chat and request numbers also restart from 0001 when the backend restarts — they are counted in memory, not saved anywhere.

## 6. Asking it to do a task

AgentWorks does not only answer questions — it can do small jobs. Say what you want in plain English, including the order or customer id when you know it.

**Sample customers and orders (all fictional):**

| Customer | Id | Plan |
|---|---|---|
| Ava Patel | CUST-101 | Pro |
| Liam Chen | CUST-102 | Free |
| Maya Rao | CUST-103 | Pro |

| Order | Customer | Item | Amount | Status |
|---|---|---|---|---|
| ORD-1001 | Ava Patel | Wireless headphones | $89.99 | Delivered (charged twice) |
| ORD-1002 | Liam Chen | USB-C hub | $34.50 | Shipped |
| ORD-1003 | Maya Rao | Mechanical keyboard | $129.00 | Delivered |

**Things you can ask it to do:**

- **Look up an order:** "What is the status of order ORD-1001?" → Delivered, Wireless headphones, $89.99.
- **Look up a customer:** ask about a customer by name or id, for example "Tell me about customer Ava Patel".
- **Open a ticket:** "Customer Ava Patel was charged twice for order ORD-1001, open a ticket for this" → a ticket is created straight away (for example `TKT-0001`, high priority, because a duplicate charge is a priority case). "My order arrived damaged, open a priority ticket for ORD-1002" also works.
- **Draft an email:** ask it to send a follow-up email to a customer. It will **draft** the email and then **stop for approval** (see §7) — a draft on its own never sends anything.

The chat shows you which tools the agent used for each answer, so you can see what it actually did.

## 7. Approvals — the human safety check

Some actions are too important to let the agent do alone: **sending an email, giving a refund, and deleting a record.** When you ask for one of these, AgentWorks does **not** do it. Instead:

1. It creates an **approval request** (with an id such as `APR-0001`).
2. The answer tells you the action is waiting for a human approval, and the request appears in the **Approvals** list (web UI and mobile Approvals tab).
3. Nothing happens until you decide.

**To approve:** click **Approve** (web UI / mobile app), or call `POST /approvals/APR-0001/approve` in the API docs. The action then runs **exactly once**.

**To reject:** click **Reject**, or call `POST /approvals/APR-0001/reject`. **Nothing runs at all.**

**Things to know:**

- Each request can be decided **only once**. Trying to approve or reject it again is refused.
- Approvals live in the backend's memory. If the backend restarts, pending approvals are gone — and the action they were holding never ran.
- Example to try: "Refund order ORD-1001 for Ava Patel" → the answer will say an approval is waiting. Approve it and the order becomes refunded; reject it and nothing changes.

## 8. When it says "I couldn't find anything"

If the question has nothing to do with the loaded documents — for example, "What is the warranty on a Mars rover battery?" — the agent will say something like:

> "I couldn't find anything relevant in the company documents for that question, so I won't guess."

That is **by design**, not a bug. It will not invent an answer. When you see this:

1. Check the documents were loaded (§4) — if not, load them and ask again.
2. Rephrase the question using words from the documents (for example, "return window" rather than "send back").
3. If the topic really is not in the documents, add the document that covers it first (a developer can do this — see the developer manual, §6.3) and ask again.

## 9. Sessions and metrics

- **Sessions:** the session list (web UI, mobile Sessions tab, or `GET /sessions`) shows past conversations. Click one to reload its history. "New chat" starts a fresh session.
- **Metrics:** the metrics panel (web UI, mobile Metrics tab, or `GET /metrics`) shows how the agent is doing: how many questions have been asked, the average time each took, how many used the AI, which embedding mode was active, and how many approvals are pending/approved/rejected. It also lists the 10 most recent requests. All of this is stored locally on the computer running the backend — nothing is sent to any outside service.

## 10. Troubleshooting

| Problem | What to do |
|---|---|
| The web UI shows nothing / cannot connect | Is the backend running? Open `http://localhost:8000/health` — it must say `{"status": "ok"}`. Is the frontend running (`npm run dev` in `frontend/`)? It proxies to port 8000, so the backend must be up first. |
| The phone app says "Could not reach the API" | Check the API address on the Settings tab (§3.2). On a physical phone it must be the PC's Wi-Fi address, not `localhost`. Check the phone and PC are on the same Wi-Fi, and the PC firewall allows port 8000. |
| "Method Not Allowed" in the browser | You opened a POST address (such as `/ingest/sample` or `/ask`) in the browser address bar. Browsers only do GET. Use the chat UI, the mobile app, or the interactive API docs at `http://localhost:8000/docs` instead. |
| Every answer says "I couldn't find anything" | The sample documents have probably not been loaded yet. Click "Ingest sample docs" (§4) and try again. |
| Answers look like plain quotes from the documents | Ollama is probably not running. That is fine — the agent is quoting the passages it found. To get drafted answers, start Ollama and pull `llama3.1:8b` and `nomic-embed-text` (see the developer manual). |
| An approval has disappeared | The backend was restarted — approvals are stored in memory and do not survive a restart. Ask for the action again and a new approval request will be created. |
| A past session is gone | Same reason — sessions are in-memory by default and reset when the backend restarts. |
| The agent did something you did not expect | Check the "tools used" shown with the answer, and the citations. If a sensitive action ran, it can only have run after a human approved it — check the Approvals list. |

## 11. What AgentWorks cannot do yet (Phase 4, not built)

- **No live public website / deployment.** It runs on your own computer only.
- **No streaming answers** — answers arrive as one block.
- **No login or user accounts.** Anyone who can reach the backend can use it. Do not expose port 8000 to the internet.
- **No real payments, emails, or customer data.** Everything is sample data, and "sending an email" only records a sent email in memory.
- **No memory that survives a restart** (sessions and approvals reset when the backend restarts, unless Redis is configured — see the developer manual).

## 12. Where to learn more

- **Architecture (picture + why):** `docs/architecture-diagram-v2.png` and `docs/architecture-why-we-use-it.md`
- **Architecture (full text):** `docs/architecture.md`
- **Developer manual (setup, code, how to change things):** `docs/developer-manual.md`
- **Project document (specification, recruiter questions, build plan):** the approved 29-page project document
- **API reference (try every endpoint in the browser):** `http://localhost:8000/docs` while the backend is running
