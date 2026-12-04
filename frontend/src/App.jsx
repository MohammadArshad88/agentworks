import { useCallback, useEffect, useState } from "react";

async function api(path, options) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new Error(`${path} failed: ${response.status}`);
  }
  return response.json();
}

// Phase 4: ask over SSE (POST /ask/stream) and call onChunk with each
// word-sized piece as it arrives. Resolves with the final "done"
// event (sources, tool calls, status, pending approval, session and
// request numbers). Throws on any failure so the caller can fall
// back to plain POST /ask.
async function streamAsk(question, sessionId, onChunk) {
  const response = await fetch("/ask/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, session_id: sessionId }),
  });
  if (!response.ok || !response.body) {
    throw new Error(`/ask/stream failed: ${response.status}`);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let done = null;
  let sawChunk = false;
  while (true) {
    const { value, done: readerDone } = await reader.read();
    if (readerDone) break;
    buffer += decoder.decode(value, { stream: true });
    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const raw = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      for (const line of raw.split("\n")) {
        if (!line.startsWith("data: ")) continue;
        const event = JSON.parse(line.slice(6));
        if (event.type === "chunk") {
          sawChunk = true;
          onChunk(event.text);
        } else if (event.type === "done") {
          done = event;
        }
      }
      boundary = buffer.indexOf("\n\n");
    }
  }
  if (!done || !sawChunk) {
    throw new Error("stream ended without a complete answer");
  }
  return done;
}

const SUGGESTIONS = [
  "What is the return window for opened electronics?",
  "What is the return window for unopened items?",
  "Customer Ava Patel was charged twice for order ORD-1001, open a ticket for this",
  "Refund order ORD-1001 for Ava Patel",
];

function Logo({ size = 36 }) {
  return (
    <svg
      className="logo"
      width={size}
      height={size}
      viewBox="0 0 64 64"
      aria-label="AgentWorks logo"
    >
      <rect width="64" height="64" rx="14" fill="#0f766e" />
      <path d="M32 12 L48 48 H40.5 L32 26.5 L23.5 48 H16 Z" fill="#ffffff" />
      <circle cx="32" cy="40" r="4.5" fill="#0f766e" />
      <circle cx="32" cy="40" r="2.2" fill="#ffffff" />
      <circle cx="18" cy="52" r="2.5" fill="#5eead4" />
      <circle cx="46" cy="52" r="2.5" fill="#5eead4" />
    </svg>
  );
}

export default function App() {
  // No session id until the first question: the backend mints the
  // next readable number (CHAT-0001, CHAT-0002, ...) and the UI
  // adopts it from the response.
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sessions, setSessions] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [health, setHealth] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [approvalBusy, setApprovalBusy] = useState("");

  const refreshSidebar = useCallback(async () => {
    try {
      const [sessionData, metricData] = await Promise.all([
        api("/sessions"),
        api("/metrics"),
      ]);
      setSessions(sessionData.sessions || []);
      setMetrics(metricData);
    } catch {
      // Sidebar data is nice-to-have; the chat still works without it.
    }
  }, []);

  useEffect(() => {
    api("/health")
      .then(setHealth)
      .catch(() => setHealth({ status: "unreachable" }));
    refreshSidebar();
  }, [refreshSidebar]);

  async function askQuestion(question) {
    setInput("");
    setError("");
    setBusy(true);
    const messageId = `m-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setMessages((prev) => [...prev, { role: "user", text: question }]);
    // Placeholder assistant message; streaming fills its text in,
    // word by word, and the "done" event fills in sources, tools
    // and the request number.
    setMessages((prev) => [
      ...prev,
      {
        id: messageId,
        role: "assistant",
        text: "",
        sources: [],
        toolCalls: [],
        status: "",
        pendingApprovalId: null,
        approvalDecided: null,
        requestId: null,
        streaming: true,
      },
    ]);
    const patchMessage = (patch) =>
      setMessages((prev) =>
        prev.map((m) => (m.id === messageId ? { ...m, ...patch } : m)),
      );
    try {
      const done = await streamAsk(question, sessionId, (text) =>
        setMessages((prev) =>
          prev.map((m) =>
            m.id === messageId ? { ...m, text: m.text + text } : m,
          ),
        ),
      );
      if (done.session_id) setSessionId(done.session_id);
      patchMessage({
        sources: done.sources || [],
        toolCalls: done.tool_calls || [],
        status: done.status,
        pendingApprovalId: done.pending_approval_id,
        requestId: done.request_id || null,
        streaming: false,
      });
    } catch {
      // Streaming failed (or the stream was incomplete): fall back to
      // the plain /ask endpoint and replace the placeholder with its
      // full answer, so the chat still works.
      try {
        const result = await api("/ask", {
          method: "POST",
          body: JSON.stringify({ question, session_id: sessionId }),
        });
        if (result.session_id) setSessionId(result.session_id);
        patchMessage({
          text: result.answer,
          sources: result.sources || [],
          toolCalls: result.tool_calls || [],
          status: result.status,
          pendingApprovalId: result.pending_approval_id,
          requestId: result.request_id || null,
          streaming: false,
        });
      } catch (err) {
        patchMessage({ text: "", streaming: false });
        setError(`Could not reach the API. Is it running on :8000? (${err.message})`);
      }
    } finally {
      setBusy(false);
      refreshSidebar();
    }
  }

  async function sendMessage(event) {
    event.preventDefault();
    const question = input.trim();
    if (!question || busy) return;
    await askQuestion(question);
  }

  async function decideApproval(approvalId, approve) {
    setApprovalBusy(approvalId);
    try {
      const result = await api(`/approvals/${approvalId}/${approve ? "approve" : "reject"}`, {
        method: "POST",
      });
      setMessages((prev) =>
        prev.map((m) =>
          m.pendingApprovalId === approvalId
            ? { ...m, approvalDecided: result.status }
            : m,
        ),
      );
      refreshSidebar();
    } catch (err) {
      setError(`Approval failed: ${err.message}`);
    } finally {
      setApprovalBusy("");
    }
  }

  async function loadSession(id) {
    try {
      const data = await api(`/sessions/${id}`);
      setSessionId(id);
      setMessages(
        (data.history || []).map((turn) => ({
          role: turn.role,
          text: turn.content,
          sources: turn.extra?.sources || [],
          toolCalls: [],
          status: turn.extra?.status || "",
          pendingApprovalId: null,
          approvalDecided: null,
          requestId: null,
        })),
      );
    } catch (err) {
      setError(`Could not load session: ${err.message}`);
    }
  }

  function startNewChat() {
    setSessionId(null);
    setMessages([]);
    setError("");
  }

  async function ingestSample() {
    setBusy(true);
    try {
      await api("/ingest/sample", { method: "POST" });
      setError("");
    } catch (err) {
      setError(`Sample ingest failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <Logo />
          <div>
            <h1>AgentWorks</h1>
            <p className="brand-sub">Support agent · RAG + tools</p>
          </div>
        </div>

        <button className="btn-primary" onClick={startNewChat}>
          + New chat
        </button>
        <button className="btn-secondary" onClick={ingestSample} disabled={busy}>
          Ingest sample docs
        </button>

        <h2>Chats</h2>
        {sessions.length === 0 ? (
          <p className="muted">No chats yet — ask your first question.</p>
        ) : (
          <ul className="session-list">
            {sessions.map((id) => (
              <li key={id}>
                <button
                  className={id === sessionId ? "active" : ""}
                  onClick={() => loadSession(id)}
                  title={id}
                >
                  <span className="session-id">{id}</span>
                  <span className="session-hint">
                    {id === sessionId ? "Current chat" : "Open chat"}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}

        {metrics && (
          <div className="metrics">
            <h2>Metrics</h2>
            <div className="metric-grid">
              <div className="metric">
                <span className="metric-value">{metrics.requests}</span>
                <span className="metric-label">Requests</span>
              </div>
              <div className="metric">
                <span className="metric-value">{metrics.avg_latency_ms} ms</span>
                <span className="metric-label">Avg latency</span>
              </div>
              <div className="metric">
                <span className="metric-value">{metrics.llm_used_requests}</span>
                <span className="metric-label">LLM runs</span>
              </div>
              <div className="metric">
                <span className="metric-value">{metrics.approvals?.pending ?? 0}</span>
                <span className="metric-label">Approvals pending</span>
              </div>
            </div>
          </div>
        )}
      </aside>

      <main className="chat">
        <header className="chat-header">
          <div>
            <h2>{sessionId ? sessionId : "New chat"}</h2>
            <p className="muted">
              Answers come from the company documents, with sources shown.
            </p>
          </div>
          <span
            className={`status-pill ${health?.status === "ok" ? "ok" : "bad"}`}
            title={health ? `API v${health.version || "?"}` : "API status unknown"}
          >
            <span className="status-dot" />
            {health ? `${health.status} · v${health.version || "?"}` : "checking…"}
          </span>
        </header>

        <div className="messages">
          {messages.length === 0 && (
            <div className="empty-state">
              <Logo size={56} />
              <h2>Ask AgentWorks anything</h2>
              <p>
                It answers from the sample company documents, looks up
                orders and customers, and opens tickets — and it always
                shows where each fact came from.
              </p>
              <div className="suggestions">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    className="suggestion"
                    onClick={() => !busy && askQuestion(s)}
                    disabled={busy}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={m.id || i} className={`message ${m.role}`}>
              <p className="message-text">{m.text}</p>
              {m.streaming && (
                <p className="muted streaming-indicator">
                  <span className="dot" />
                  <span className="dot" />
                  <span className="dot" />
                </p>
              )}
              {m.role === "assistant" && m.sources?.length > 0 && (
                <div className="sources">
                  <strong>Sources</strong>
                  <ul>
                    {m.sources.map((s) => (
                      <li key={s.chunk_id}>
                        {s.title} <span className="muted">({s.doc_id}) · score {s.score}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {m.role === "assistant" && m.toolCalls?.length > 0 && (
                <p className="muted tools-line">
                  Tools: {m.toolCalls.map((t) => t.tool).join(", ")}
                </p>
              )}
              {m.role === "assistant" && (m.requestId || m.status) && (
                <p className="message-meta">
                  {m.requestId && <span>{m.requestId}</span>}
                  {m.requestId && m.status && <span> · </span>}
                  {m.status && <span>{m.status}</span>}
                </p>
              )}
              {m.pendingApprovalId && (
                <div className="approval">
                  {m.approvalDecided ? (
                    <p>Approval {m.pendingApprovalId}: {m.approvalDecided}.</p>
                  ) : (
                    <>
                      <p>
                        This needs human approval before it runs:{" "}
                        <strong>{m.pendingApprovalId}</strong>
                      </p>
                      <div className="approval-actions">
                        <button
                          className="btn-approve"
                          onClick={() => decideApproval(m.pendingApprovalId, true)}
                          disabled={approvalBusy === m.pendingApprovalId}
                        >
                          Approve
                        </button>
                        <button
                          className="btn-reject"
                          onClick={() => decideApproval(m.pendingApprovalId, false)}
                          disabled={approvalBusy === m.pendingApprovalId}
                        >
                          Reject
                        </button>
                      </div>
                    </>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
        {error && <p className="error">{error}</p>}
        <form onSubmit={sendMessage} className="composer">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask the agent…"
            disabled={busy}
            aria-label="Ask the agent"
          />
          <button type="submit" disabled={busy || !input.trim()}>
            {busy ? "Thinking…" : "Send"}
          </button>
        </form>
      </main>
    </div>
  );
}
