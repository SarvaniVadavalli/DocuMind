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
        title="Attach PDF"
        aria-label="Attach PDF"
      >
        {loading ? "Uploading..." : "+ PDF"}
      </button>

      {(loading || error || result) && (
        <div className="upload-feedback" aria-live="polite">
          {loading && <span className="status-text">Uploading...</span>}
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
                  Warning: pages without text:{" "}
                  {result.pagesWithoutText.join(", ")}.
                </span>
              )}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
