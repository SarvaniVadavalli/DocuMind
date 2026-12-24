import { useState } from "react";
import { authFetch, getErrorMessage } from "./api.js";

export default function Upload({ onUnauthorized }) {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  function handleFileChange(event) {
    const selected = event.target.files?.[0] ?? null;
    setFile(selected);
    setError("");
    setResult(null);
  }

  async function handleSubmit(event) {
    event.preventDefault();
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
    <section className="upload-section">
      <form className="upload-form" onSubmit={handleSubmit}>
        <input
          type="file"
          accept=".pdf"
          onChange={handleFileChange}
          aria-label="PDF file"
        />
        <button type="submit" disabled={loading || !file}>
          {loading ? "Uploading..." : "Upload"}
        </button>
      </form>

      {loading && <p>Uploading...</p>}

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {result && (
        <div className="upload-success">
          Uploaded <strong>{result.filename}</strong> ({result.chunkCount}{" "}
          {result.chunkCount === 1 ? "chunk" : "chunks"} indexed).
          {result.pagesWithoutText.length > 0 && (
            <p className="upload-note">
              Pages without text: {result.pagesWithoutText.join(", ")}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
