import { useState } from "react";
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
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  function handleLogin(accessToken) {
    setToken(accessToken);
    setTokenState(accessToken);
  }

  function handleLogout() {
    clearToken();
    setTokenState("");
    setQuestion("");
    setAnswer("");
    setSources([]);
    setLoading(false);
    setError("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || loading) return;

    setLoading(true);
    setError("");
    setAnswer("");
    setSources([]);

    try {
      const response = await authFetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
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

      setAnswer(data?.answer ?? "");
      setSources(Array.isArray(data?.sources) ? data.sources : []);
    } catch {
      setError("Network error: could not reach the server.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="container">
      <div className="header-row">
        <div>
          <h1>DocuMind</h1>
          <p className="subtitle">Ask a question about your uploaded PDFs.</p>
        </div>
        {token && (
          <button type="button" className="logout-btn" onClick={handleLogout}>
            Logout
          </button>
        )}
      </div>

      {!token ? (
        <Auth onLogin={handleLogin} />
      ) : (
        <>
          <Upload onUnauthorized={handleLogout} />

          <form className="ask-form" onSubmit={handleSubmit}>
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question..."
              aria-label="Question"
            />
            <button type="submit" disabled={loading || !question.trim()}>
              {loading ? "Asking..." : "Ask"}
            </button>
          </form>
          {loading && <p>Searching your documents...</p>}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}

          {answer && (
            <section className="result">
              <h2>Answer</h2>
              <p className="answer">{answer}</p>

              {sources.length > 0 && (
                <div className="sources">
                  <h3>Sources</h3>
                  <ul>
                    {sources.map((source) => (
                      <li key={`${source.label}-${source.filename}-${source.page}`}>
                        [{source.label}] {source.filename} — Page {source.page}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}
        </>
      )}
    </main>
  );
}
