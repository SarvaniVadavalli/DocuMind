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
import Sidebar from "./Sidebar.jsx";
import Upload from "./Upload.jsx";

export default function App() {
  const [token, setTokenState] = useState(() => getToken());
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const messagesEndRef = useRef(null);
  const askSeqRef = useRef(0);
  const loadSeqRef = useRef(0);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function refreshConversations() {
    try {
      const response = await authFetch("/api/conversations");
      if (response.status === 401) {
        handleLogout();
        return;
      }
      if (!response.ok) return;
      const data = await response.json().catch(() => null);
      if (Array.isArray(data?.conversations)) {
        setConversations(data.conversations);
      }
    } catch {
      // Ignore transient network errors when refreshing sidebar
    }
  }

  useEffect(() => {
    if (!token) return;
    refreshConversations();
  }, [token]);

  function handleLogin(accessToken) {
    setToken(accessToken);
    setTokenState(accessToken);
  }

  function handleLogout() {
    askSeqRef.current += 1;
    loadSeqRef.current += 1;
    clearToken();
    setTokenState("");
    setConversations([]);
    setActiveId(null);
    setSidebarOpen(false);
    setQuestion("");
    setMessages([]);
    setLoading(false);
    setError("");
  }

  function handleNewChat() {
    askSeqRef.current += 1;
    loadSeqRef.current += 1;
    setActiveId(null);
    setMessages([]);
    setError("");
    setLoading(false);
    setSidebarOpen(false);
  }

  async function handleSelectConversation(id) {
    askSeqRef.current += 1;
    const seq = ++loadSeqRef.current;
    setActiveId(id);
    setMessages([]);
    setError("");
    setLoading(false);
    setSidebarOpen(false);

    try {
      const response = await authFetch(`/api/conversations/${id}/messages`);
      if (response.status === 401) {
        handleLogout();
        return;
      }
      const data = await response.json().catch(() => null);
      if (seq !== loadSeqRef.current) return;

      if (!response.ok) {
        setError(
          getErrorMessage(data, `Request failed with status ${response.status}.`)
        );
        return;
      }

      if (Array.isArray(data?.messages)) {
        setMessages(data.messages);
      }
    } catch {
      if (seq === loadSeqRef.current) {
        setError("Network error: could not reach the server.");
      }
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || loading) return;

    const seq = ++askSeqRef.current;
    const history = messages.slice(-4).map((msg) => ({
      role: msg.role,
      content: msg.text,
    }));
    const body = { question: trimmed, history };
    if (activeId) {
      body.conversation_id = activeId;
    }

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
        body: JSON.stringify(body),
      });

      if (response.status === 401) {
        handleLogout();
        return;
      }

      const data = await response.json().catch(() => null);
      if (seq !== askSeqRef.current) {
        if (response.ok) refreshConversations();
        return;
      }

      if (!response.ok) {
        setError(
          getErrorMessage(data, `Request failed with status ${response.status}.`)
        );
        return;
      }

      if (data?.conversation_id) {
        setActiveId(data.conversation_id);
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
      refreshConversations();
    } catch {
      if (seq === askSeqRef.current) {
        setError("Network error: could not reach the server.");
      }
    } finally {
      if (seq === askSeqRef.current) {
        setLoading(false);
      }
    }
  }

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div className="top-bar-inner">
          <div className="top-bar-left">
            {token && (
              <button
                type="button"
                className="menu-btn"
                onClick={() => setSidebarOpen((prev) => !prev)}
                aria-label="Toggle conversations"
              >
                ☰
              </button>
            )}
            <span className="brand">DocuMind</span>
          </div>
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
        <div className="workspace">
          <Sidebar
            conversations={conversations}
            activeId={activeId}
            isOpen={sidebarOpen}
            onClose={() => setSidebarOpen(false)}
            onNewChat={handleNewChat}
            onSelect={handleSelectConversation}
          />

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
        </div>
      )}
    </div>
  );
}
