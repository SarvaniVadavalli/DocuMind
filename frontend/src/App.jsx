import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  authFetch,
  clearToken,
  getErrorMessage,
  getToken,
  renameChat,
  setToken,
} from "./api.js";
import Auth from "./Auth.jsx";
import Sidebar from "./Sidebar.jsx";
import Upload from "./Upload.jsx";

const THEME_KEY = "documind_theme";

function getInitialTheme() {
  const saved = localStorage.getItem(THEME_KEY);
  if (saved === "light" || saved === "dark") return saved;
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

export default function App() {
  const [token, setTokenState] = useState(() => getToken());
  const [profile, setProfile] = useState(null);
  const [theme, setTheme] = useState(() => getInitialTheme());
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [chatFiles, setChatFiles] = useState([]);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copiedId, setCopiedId] = useState(null);
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);
  const askSeqRef = useRef(0);
  const loadSeqRef = useRef(0);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [question]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  function toggleTheme() {
    setTheme((prev) => (prev === "light" ? "dark" : "light"));
  }

  async function handleCopy(msgId, text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(msgId);
      setTimeout(() => {
        setCopiedId((current) => (current === msgId ? null : current));
      }, 1500);
    } catch {
      // Ignore clipboard permission errors
    }
  }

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

  async function loadProfile() {
    try {
      const response = await authFetch("/api/me");
      if (response.status === 401) {
        handleLogout();
        return;
      }
      if (!response.ok) return;
      const data = await response.json().catch(() => null);
      if (data?.email) {
        setProfile(data);
      }
    } catch {
      // Ignore transient network errors when loading profile
    }
  }

  useEffect(() => {
    if (!token) return;
    refreshConversations();
    loadProfile();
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
    setProfile(null);
    setConversations([]);
    setActiveId(null);
    setChatFiles([]);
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
    setChatFiles([]);
    setMessages([]);
    setError("");
    setLoading(false);
    setSidebarOpen(false);
  }

  async function handleRenameConversation(chatId, newTitle) {
    const response = await renameChat(chatId, newTitle);
    if (response.status === 401) {
      handleLogout();
      throw new Error("Session expired.");
    }
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      throw new Error(
        getErrorMessage(data, `Rename failed with status ${response.status}.`)
      );
    }
    setConversations((prev) =>
      prev.map((conv) =>
        conv.id === chatId ? { ...conv, title: data.title } : conv
      )
    );
  }

  function handleUploaded({ conversationId, uploadedFiles }) {
    if (conversationId && !activeId) {
      setActiveId(conversationId);
      refreshConversations();
    }
    if (uploadedFiles.length > 0) {
      setChatFiles((prev) =>
        Array.from(new Set([...prev, ...uploadedFiles]))
      );
    }
  }

  async function handleSelectConversation(id) {
    askSeqRef.current += 1;
    const seq = ++loadSeqRef.current;
    setActiveId(id);
    setChatFiles([]);
    setMessages([]);
    setError("");
    setLoading(false);
    setSidebarOpen(false);

    try {
      const [msgResp, filesResp] = await Promise.all([
        authFetch(`/api/conversations/${id}/messages`),
        authFetch(`/api/conversations/${id}/files`),
      ]);
      if (msgResp.status === 401 || filesResp.status === 401) {
        handleLogout();
        return;
      }
      const msgData = await msgResp.json().catch(() => null);
      const filesData = await filesResp.json().catch(() => null);
      if (seq !== loadSeqRef.current) return;

      if (!msgResp.ok) {
        setError(
          getErrorMessage(
            msgData,
            `Request failed with status ${msgResp.status}.`
          )
        );
        return;
      }

      if (Array.isArray(msgData?.messages)) {
        setMessages(msgData.messages);
      }
      if (filesResp.ok && Array.isArray(filesData?.files)) {
        setChatFiles(filesData.files);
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
          <div className="top-bar-right">
            <button
              type="button"
              className="theme-btn"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
              title={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
            >
              {theme === "dark" ? (
                <svg
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <circle cx="12" cy="12" r="4" />
                  <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
                </svg>
              ) : (
                <svg
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              )}
            </button>
          </div>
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
            profile={profile}
            isOpen={sidebarOpen}
            onClose={() => setSidebarOpen(false)}
            onNewChat={handleNewChat}
            onSelect={handleSelectConversation}
            onRename={handleRenameConversation}
            onLogout={handleLogout}
          />

          <main className="chat-layout">
            <div className="message-list">
              {messages.length === 0 && !loading ? (
                <div className="empty-state">
                  <p className="empty-title">Ask anything about your PDFs</p>
                  <p className="empty-hint">
                    Click + below to attach a PDF, then ask a question.
                  </p>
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
                      <div className="assistant-meta">
                        {msg.sources?.length > 0 && (
                          <div className="source-chips">
                            {msg.sources.map((source, idx) => (
                              <span
                                key={`${msg.id}-${source.label}-${idx}`}
                                className="source-chip"
                              >
                                {source.label}: {source.filename}, page{" "}
                                {source.page}
                              </span>
                            ))}
                          </div>
                        )}
                        <button
                          type="button"
                          className="copy-btn"
                          onClick={() => handleCopy(msg.id, msg.text)}
                          aria-label={copiedId === msg.id ? "Copied" : "Copy answer"}
                          title={copiedId === msg.id ? "Copied" : "Copy answer"}
                        >
                          {copiedId === msg.id ? (
                            <svg
                              width="14"
                              height="14"
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="2.2"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              aria-hidden="true"
                            >
                              <polyline points="20 6 9 17 4 12" />
                            </svg>
                          ) : (
                            <svg
                              width="14"
                              height="14"
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="2"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              aria-hidden="true"
                            >
                              <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                            </svg>
                          )}
                        </button>
                      </div>
                    </div>
                  )
                )
              )}

              {loading && (
                <div className="msg-row msg-row-assistant">
                  <p className="thinking-text">
                    <span className="thinking-dot" aria-hidden="true" />
                    Thinking...
                  </p>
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
              {chatFiles.length > 0 && (
                <div className="chat-files-bar" aria-label="Uploaded PDFs in this chat">
                  {chatFiles.map((name) => (
                    <span key={name} className="chat-file-pill">
                      {name}
                    </span>
                  ))}
                </div>
              )}
              <form className="composer" onSubmit={handleSubmit}>
                <Upload
                  key={activeId || "new"}
                  conversationId={activeId}
                  onUnauthorized={handleLogout}
                  onUploaded={handleUploaded}
                />
                <textarea
                  ref={textareaRef}
                  rows={1}
                  className="composer-input"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleSubmit(e);
                    }
                  }}
                  placeholder="Ask a question..."
                  aria-label="Question"
                />
                <button
                  type="submit"
                  className="send-btn"
                  disabled={loading || !question.trim()}
                  aria-label="Send message"
                  title="Send message"
                >
                  <svg
                    width="18"
                    height="18"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.4"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M12 19V5M5 12l7-7 7 7" />
                  </svg>
                </button>
              </form>
            </div>
          </main>
        </div>
      )}
    </div>
  );
}
