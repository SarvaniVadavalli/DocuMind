import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  authFetch,
  clearToken,
  getErrorMessage,
  getToken,
  setToken,
} from "./api.js";
import Auth from "./Auth.jsx";
import Upload from "./Upload.jsx";

export default function App() {
  const [token, setTokenState] = useState(() => getToken());
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;

    async function loadHistory() {
      try {
        const response = await authFetch("/api/chat/history");
        if (response.status === 401) {
          if (!cancelled) handleLogout();
          return;
        }
        if (!response.ok) return;
        const data = await response.json().catch(() => null);
        if (!cancelled && Array.isArray(data?.messages)) {
          setMessages(data.messages);
        }
      } catch {
        // Ignore transient network errors when loading initial history
      }
    }

    loadHistory();
    return () => {
      cancelled = true;
    };
  }, [token]);

  function handleLogin(accessToken) {
    setToken(accessToken);
    setTokenState(accessToken);
  }

  function handleLogout() {
    clearToken();
    setTokenState("");
    setQuestion("");
    setMessages([]);
    setLoading(false);
    setError("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || loading) return;

    const history = messages.slice(-4).map((msg) => ({
      role: msg.role,
      content: msg.text,
    }));

    setMessages((prev) => [
      ...prev,
      { id: Date.now() + "-user", role: "user", text: trimmed },
    ]);
    setQuestion("");
    setLoading(true);
    setError("");

    try {
      const response = await authFetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmed, history }),
      });

      if (response.status === 401) {
        handleLogout();
        return;
      }

      const data = await response.json().catch(() => null);

      if (!response.ok) {
        setError(
          getErrorMessage(data, `Request failed with status ${response.status}.`)
        );
        return;
      }

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + "-assistant",
          role: "assistant",
          text: data?.answer ?? "",
          sources: Array.isArray(data?.sources) ? data.sources : [],
        },
      ]);
    } catch {
      setError("Network error: could not reach the server.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div className="top-bar-inner">
          <span className="brand">DocuMind</span>
          {token && (
            <button type="button" className="logout-btn" onClick={handleLogout}>
              Logout
            </button>
          )}
        </div>
      </header>

      {!token ? (
        <main className="auth-page">
          <Auth onLogin={handleLogin} />
        </main>
      ) : (
        <main className="chat-layout">
          <div className="message-list">
            {messages.length === 0 && !loading ? (
              <div className="empty-state">
                <p>Upload a PDF, then ask a question about it</p>
              </div>
            ) : (
              messages.map((msg) =>
                msg.role === "user" ? (
                  <div key={msg.id} className="msg-row msg-row-user">
                    <div className="user-bubble">{msg.text}</div>
                  </div>
                ) : (
                  <div key={msg.id} className="msg-row msg-row-assistant">
                    <div className="assistant-text">
                      <ReactMarkdown>{msg.text}</ReactMarkdown>
                    </div>
                    {msg.sources?.length > 0 && (
                      <div className="source-chips">
                        {msg.sources.map((source, idx) => (
                          <span
                            key={`${msg.id}-${source.label}-${idx}`}
                            className="source-chip"
                          >
                            {source.label}: {source.filename}, page {source.page}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )
              )
            )}

            {loading && (
              <div className="msg-row msg-row-assistant">
                <p className="thinking-text">Thinking...</p>
              </div>
            )}

            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}

            <div ref={messagesEndRef} />
          </div>

          <div className="composer-wrap">
            <form className="composer" onSubmit={handleSubmit}>
              <Upload onUnauthorized={handleLogout} />
              <input
                type="text"
                className="composer-input"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask a question..."
                aria-label="Question"
              />
              <button
                type="submit"
                className="send-btn"
                disabled={loading || !question.trim()}
              >
                Send
              </button>
            </form>
          </div>
        </main>
      )}
    </div>
  );
}
