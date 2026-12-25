import { useState } from "react";
import { getErrorMessage } from "./api.js";

export default function Auth({ onLogin }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  function switchMode() {
    setMode((prev) => (prev === "login" ? "register" : "login"));
    setError("");
    setMessage("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password || loading) return;

    setLoading(true);
    setError("");
    setMessage("");

    const endpoint =
      mode === "login" ? "/api/auth/login" : "/api/auth/register";

    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: trimmedEmail, password }),
      });

      const data = await response.json().catch(() => null);

      if (!response.ok) {
        setError(
          getErrorMessage(data, `Request failed with status ${response.status}.`)
        );
        return;
      }

      if (mode === "register") {
        setMode("login");
        setPassword("");
        setMessage("Account created. Please log in.");
        return;
      }

      if (data?.access_token) {
        onLogin(data.access_token);
      } else {
        setError("Login succeeded but no token was returned.");
      }
    } catch {
      setError("Network error: could not reach the server.");
    } finally {
      setLoading(false);
    }
  }

  const isLogin = mode === "login";

  return (
    <div className="auth-grid">
      <section className="auth-editorial" aria-label="Product overview">
        <h1 className="auth-headline">
          Ask your documents. Check every answer.
        </h1>
        <p className="auth-lead">
          Upload your PDFs and get clear answers grounded in your files, with
          page-level citations you can verify in seconds.
        </p>

        <div className="auth-example">
          <span className="auth-example-badge">Example</span>
          <p className="auth-example-q">
            “What is the refund window for annual plans?”
          </p>
          <p className="auth-example-a">
            Annual plans are eligible for a full refund within 14 days of the
            initial purchase date [S1].
          </p>
          <span className="auth-example-chip">S1: Billing Policy.pdf, page 4</span>
        </div>
      </section>

      <section className="auth-section">
        <h2>{isLogin ? "Log in" : "Create account"}</h2>
        <p className="auth-subheading">
          {isLogin
            ? "Sign in to access your documents and conversations."
            : "Register to start uploading PDFs and asking questions."}
        </p>

        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="auth-field">
            <label htmlFor="auth-email">Email</label>
            <input
              id="auth-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
              required
            />
          </div>

          <div className="auth-field">
            <label htmlFor="auth-password">Password</label>
            <div className="password-wrap">
              <input
                id="auth-password"
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={isLogin ? "Enter your password" : "8+ characters"}
                autoComplete={isLogin ? "current-password" : "new-password"}
                required
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          <button
            type="submit"
            className="auth-submit"
            disabled={loading || !email.trim() || !password}
          >
            {loading
              ? isLogin
                ? "Logging in..."
                : "Registering..."
              : isLogin
              ? "Log in"
              : "Register"}
          </button>
        </form>

        {message && <p className="auth-message">{message}</p>}

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        <p className="auth-switch">
          {isLogin ? "Need an account?" : "Already have an account?"}{" "}
          <button type="button" className="link-btn" onClick={switchMode}>
            {isLogin ? "Register" : "Log in"}
          </button>
        </p>
      </section>
    </div>
  );
}
