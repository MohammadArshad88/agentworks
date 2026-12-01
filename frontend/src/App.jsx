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

function newSessionId() {
  return `web-${Math.random().toString(36).slice(2, 8)}`;
}

export default function App() {
  const [sessionId, setSessionId] = useState(newSessionId);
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

  async function sendMessage(event) {
    event.preventDefault();
    const question = input.trim();
    if (!question || busy) return;
    setInput("");
    setError("");
    setBusy(true);
    const userMessage = { role: "user", text: question };
    setMessages((prev) => [...prev, userMessage]);
    try {
      const result = await api("/ask", {
        method: "POST",
        body: JSON.stringify({ question, session_id: sessionId }),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: result.answer,
          sources: result.sources || [],
          toolCalls: result.tool_calls || [],
          status: result.status,
          pendingApprovalId: result.pending_approval_id,
          approvalDecided: null,
        },
      ]);
    } catch (err) {
      setError(`Could not reach the API. Is it running on :8000? (${err.message})`);
    } finally {
      setBusy(false);
      refreshSidebar();
    }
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
        })),
      );
    } catch (err) {
      setError(`Could not load session: ${err.message}`);
    }
  }

  function startNewChat() {
    setSessionId(newSessionId());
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
        <h1>AgentWorks</h1>
        <p className="health">
          API: {health ? `${health.status} (v${health.version || "?"})` : "checking…"}
        </p>
        <button onClick={startNewChat}>+ New chat</button>
        <button onClick={ingestSample} disabled={busy}>
          Ingest sample docs
        </button>
        <h2>Sessions</h2>
        {sessions.length === 0 ? (
          <p className="muted">No sessions yet.</p>
        ) : (
          <ul>
            {sessions.map((id) => (
              <li key={id}>
                <button
                  className={id === sessionId ? "active" : ""}
                  onClick={() => loadSession(id)}
                >
                  {id}
                </button>
              </li>
            ))}
          </ul>
        )}
        {metrics && (
          <div className="metrics">
            <h2>Metrics</h2>
            <p>Requests: {metrics.requests}</p>
            <p>Avg latency: {metrics.avg_latency_ms} ms</p>
            <p>LLM runs: {metrics.llm_used_requests}</p>
            <p>Approvals pending: {metrics.approvals?.pending ?? 0}</p>
          </div>
        )}
      </aside>

      <main className="chat">
        <div className="messages">
          {messages.length === 0 && (
            <p className="muted">
              Ask about the sample company docs — try “What is the return window for
              opened electronics?” or “Refund order ORD-1001 for Ava Patel”.
            </p>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`message ${m.role}`}>
              <p>{m.text}</p>
              {m.role === "assistant" && m.sources?.length > 0 && (
                <div className="sources">
                  <strong>Sources:</strong>
                  <ul>
                    {m.sources.map((s) => (
                      <li key={s.chunk_id}>
                        {s.title} ({s.doc_id}) — score {s.score}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {m.role === "assistant" && m.toolCalls?.length > 0 && (
                <p className="muted">
                  Tools: {m.toolCalls.map((t) => t.tool).join(", ")}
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
                      <button
                        onClick={() => decideApproval(m.pendingApprovalId, true)}
                        disabled={approvalBusy === m.pendingApprovalId}
                      >
                        Approve
                      </button>
                      <button
                        onClick={() => decideApproval(m.pendingApprovalId, false)}
                        disabled={approvalBusy === m.pendingApprovalId}
                      >
                        Reject
                      </button>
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
          />
          <button type="submit" disabled={busy || !input.trim()}>
            {busy ? "Thinking…" : "Send"}
          </button>
        </form>
      </main>
    </div>
  );
}
