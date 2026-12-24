import { useState } from "react";
import { getErrorMessage } from "./api.js";

export default function Auth({ onLogin }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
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
    <section className="auth-section">
      <h2>{isLogin ? "Log in" : "Register"}</h2>

      <form className="auth-form" onSubmit={handleSubmit}>
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Email"
          aria-label="Email"
          required
        />
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder={isLogin ? "Password" : "Password (8+ characters)"}
          aria-label="Password"
          required
        />
        <button
          type="submit"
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

      {message && <p className="upload-success">{message}</p>}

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
  );
}
