import { useRef, useState } from "react";
import { authFetch, getErrorMessage } from "./api.js";

const MAX_FILES = 5;

export default function Upload({
  conversationId,
  onUnauthorized,
  onUploaded,
}) {
  const fileInputRef = useRef(null);
  const [loading, setLoading] = useState(false);
  const [selectedNames, setSelectedNames] = useState([]);
  const [error, setError] = useState("");
  const [results, setResults] = useState([]);

  async function handleFileChange(event) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (files.length === 0 || loading) return;

    if (files.length > MAX_FILES) {
      setSelectedNames([]);
      setResults([]);
      setError(`You can upload at most ${MAX_FILES} PDFs at a time.`);
      return;
    }

    setLoading(true);
    setSelectedNames(files.map((f) => f.name));
    setError("");
    setResults([]);

    const formData = new FormData();
    if (conversationId) {
      formData.append("conversation_id", conversationId);
    }
    for (const file of files) {
      formData.append("files", file);
    }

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

      const nextResults = Array.isArray(data?.results) ? data.results : [];
      setResults(nextResults);
      const uploadedFiles = nextResults
        .filter((item) => item.status === "ok")
        .map((item) => item.filename);
      if (onUploaded && (data?.conversation_id || uploadedFiles.length > 0)) {
        onUploaded({
          conversationId: data?.conversation_id ?? null,
          uploadedFiles,
        });
      }
    } catch {
      setError("Network error: could not reach the server.");
    } finally {
      setLoading(false);
    }
  }

  function handleDismiss() {
    setSelectedNames([]);
    setError("");
    setResults([]);
  }

  return (
    <div className="upload-inline">
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf"
        multiple
        onChange={handleFileChange}
        className="sr-only"
        aria-label="Attach PDFs"
      />

      <button
        type="button"
        className="attach-btn"
        onClick={() => fileInputRef.current?.click()}
        disabled={loading}
        title={loading ? "Uploading PDFs..." : "Attach PDFs (up to 5)"}
        aria-label={loading ? "Uploading PDFs" : "Attach PDFs"}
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

      {(loading || error || results.length > 0) && (
        <div className="upload-feedback" aria-live="polite">
          <div className="upload-feedback-body">
            {loading && (
              <span className="status-text">
                Uploading {selectedNames.join(", ")}...
              </span>
            )}
            {error && (
              <span className="error-inline" role="alert">
                {error}
              </span>
            )}
            {results.length > 0 && (
              <ul className="upload-result-list">
                {results.map((item, idx) => (
                  <li
                    key={`${item.filename}-${idx}`}
                    className={
                      item.status === "ok" ? "success-inline" : "error-inline"
                    }
                  >
                    <strong>{item.filename}</strong>:{" "}
                    {item.status === "ok" ? (
                      <>
                        {item.chunks_count}{" "}
                        {item.chunks_count === 1 ? "chunk" : "chunks"} indexed.
                        {item.pages_without_text?.length > 0 && (
                          <span className="warning-inline">
                            {" "}
                            Pages without text:{" "}
                            {item.pages_without_text.join(", ")}.
                          </span>
                        )}
                      </>
                    ) : (
                      item.reason
                    )}
                  </li>
                ))}
              </ul>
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
