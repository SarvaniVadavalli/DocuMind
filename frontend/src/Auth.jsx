import { useState } from "react";
import { getErrorMessage } from "./api.js";

function getInitialResetToken() {
  const params = new URLSearchParams(window.location.search);
  return params.get("reset_token") || "";
}

export default function Auth({ onLogin }) {
  const initialToken = getInitialResetToken();
  const [mode, setMode] = useState(initialToken ? "reset" : "login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [resetToken, setResetToken] = useState(initialToken);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  function goToMode(nextMode) {
    setMode(nextMode);
    setError("");
    setMessage("");
    setPassword("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (loading) return;

    setLoading(true);
    setError("");
    setMessage("");

    try {
      if (mode === "forgot") {
        const trimmedEmail = email.trim();
        if (!trimmedEmail) return;
        const response = await fetch("/api/auth/forgot-password", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: trimmedEmail }),
        });
        const data = await response.json().catch(() => null);
        if (!response.ok) {
          setError(
            getErrorMessage(data, `Request failed with status ${response.status}.`)
          );
          return;
        }
        setMessage(
          data?.message ||
            "If an account with that email exists, a password reset link has been generated."
        );
        return;
      }

      if (mode === "reset") {
        const trimmedToken = resetToken.trim();
        if (!trimmedToken || !password) return;
        const response = await fetch("/api/auth/reset-password", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token: trimmedToken, password }),
        });
        const data = await response.json().catch(() => null);
        if (!response.ok) {
          setError(
            getErrorMessage(data, `Request failed with status ${response.status}.`)
          );
          return;
        }
        window.history.replaceState({}, "", window.location.pathname);
        setResetToken("");
        setPassword("");
        setMode("login");
        setMessage(data?.message || "Password has been reset. Please log in.");
        return;
      }

      const trimmedEmail = email.trim();
      if (!trimmedEmail || !password) return;
      const endpoint =
        mode === "login" ? "/api/auth/login" : "/api/auth/register";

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

  const titleMap = {
    login: "Log in",
    register: "Create account",
    forgot: "Forgot password",
    reset: "Reset password",
  };

  const subtitleMap = {
    login: "Sign in to access your documents and conversations.",
    register: "Register to start uploading PDFs and asking questions.",
    forgot: "Enter your email to generate a reset link.",
    reset: "Enter your reset token and choose a new password.",
  };

  const isDisabled =
    loading ||
    (mode === "forgot" && !email.trim()) ||
    (mode === "reset" && (!resetToken.trim() || !password)) ||
    ((mode === "login" || mode === "register") &&
      (!email.trim() || !password));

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
        <h2>{titleMap[mode]}</h2>
        <p className="auth-subheading">{subtitleMap[mode]}</p>

        <form className="auth-form" onSubmit={handleSubmit}>
          {mode !== "reset" && (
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
          )}

          {mode === "reset" && (
            <div className="auth-field">
              <label htmlFor="auth-reset-token">Reset token</label>
              <input
                id="auth-reset-token"
                type="text"
                value={resetToken}
                onChange={(e) => setResetToken(e.target.value)}
                placeholder="Paste reset token"
                required
              />
            </div>
          )}

          {mode !== "forgot" && (
            <div className="auth-field">
              <label htmlFor="auth-password">
                {mode === "reset" ? "New password" : "Password"}
              </label>
              <div className="password-wrap">
                <input
                  id="auth-password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={
                    mode === "login" ? "Enter your password" : "8+ characters"
                  }
                  autoComplete={
                    mode === "login" ? "current-password" : "new-password"
                  }
                  required
                />
                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  title={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? (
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
                      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
                      <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
                      <line x1="1" y1="1" x2="23" y2="23" />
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
                      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                      <circle cx="12" cy="12" r="3" />
                    </svg>
                  )}
                </button>
              </div>
              {mode === "login" && (
                <button
                  type="button"
                  className="forgot-link"
                  onClick={() => goToMode("forgot")}
                >
                  Forgot password?
                </button>
              )}
            </div>
          )}

          <button type="submit" className="auth-submit" disabled={isDisabled}>
            {loading
              ? "Please wait..."
              : mode === "login"
              ? "Log in"
              : mode === "register"
              ? "Register"
              : mode === "forgot"
              ? "Send reset link"
              : "Reset password"}
          </button>
        </form>

        {message && <p className="auth-message">{message}</p>}

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        <p className="auth-switch">
          {mode === "login" ? (
            <>
              Need an account?{" "}
              <button
                type="button"
                className="link-btn"
                onClick={() => goToMode("register")}
              >
                Register
              </button>
            </>
          ) : (
            <>
              Already have an account?{" "}
              <button
                type="button"
                className="link-btn"
                onClick={() => goToMode("login")}
              >
                Log in
              </button>
            </>
          )}
        </p>
      </section>
    </div>
  );
}
