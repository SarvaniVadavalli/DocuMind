import { useRef, useState } from "react";
import { authFetch, getErrorMessage } from "./api.js";

export default function Upload({ onUnauthorized }) {
  const fileInputRef = useRef(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  async function handleFileChange(event) {
    const file = event.target.files?.[0] ?? null;
    event.target.value = "";
    if (!file || loading) return;

    setLoading(true);
    setError("");
    setResult(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await authFetch("/api/upload", {
        method: "POST",
        body: formData,
      });

      if (response.status === 401) {
        onUnauthorized();
        return;
      }

      const data = await response.json().catch(() => null);

      if (!response.ok) {
        setError(
          getErrorMessage(data, `Upload failed with status ${response.status}.`)
        );
        return;
      }

      setResult({
        filename: data?.filename ?? file.name,
        chunkCount: Array.isArray(data?.chunks) ? data.chunks.length : 0,
        pagesWithoutText: Array.isArray(data?.pages_without_text)
          ? data.pages_without_text
          : [],
      });
    } catch {
      setError("Network error: could not reach the server.");
    } finally {
      setLoading(false);
    }
  }

  function handleDismiss() {
    setError("");
    setResult(null);
  }

  return (
    <div className="upload-inline">
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf"
        onChange={handleFileChange}
        className="sr-only"
        aria-label="Attach PDF"
      />

      <button
        type="button"
        className="attach-btn"
        onClick={() => fileInputRef.current?.click()}
        disabled={loading}
        title={loading ? "Uploading PDF..." : "Attach PDF"}
        aria-label={loading ? "Uploading PDF" : "Attach PDF"}
      >
        {loading ? (
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="9" opacity="0.3" />
            <path d="M12 3a9 9 0 0 1 9 9" />
          </svg>
        ) : (
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            aria-hidden="true"
          >
            <path d="M12 5v14M5 12h14" />
          </svg>
        )}
      </button>

      {(loading || error || result) && (
        <div className="upload-feedback" aria-live="polite">
          <div className="upload-feedback-body">
            {loading && <span className="status-text">Uploading PDF...</span>}
            {error && (
              <span className="error-inline" role="alert">
                {error}
              </span>
            )}
            {result && (
              <span className="success-inline">
                Uploaded <strong>{result.filename}</strong> ({result.chunkCount}{" "}
                {result.chunkCount === 1 ? "chunk" : "chunks"} indexed).
                {result.pagesWithoutText.length > 0 && (
                  <span className="warning-inline">
                    {" "}
                    Pages without text: {result.pagesWithoutText.join(", ")}.
                  </span>
                )}
              </span>
            )}
          </div>
          {!loading && (
            <button
              type="button"
              className="dismiss-btn"
              onClick={handleDismiss}
              aria-label="Dismiss upload status"
              title="Dismiss"
            >
              ×
            </button>
          )}
        </div>
      )}
    </div>
  );
}
