import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def generate_answer(prompt: str) -> str:
    """Send the RAG prompt to Groq's chat completions API and return the answer text."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "").strip()

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing from environment.")
    if not model:
        raise RuntimeError("GROQ_MODEL is missing from environment.")

    try:
        response = httpx.post(
            GROQ_API_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
            },
            timeout=30.0,
        )
        response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise RuntimeError("LLM request timed out.") from exc
    except httpx.RequestError as exc:
        raise RuntimeError("Network error while calling LLM.") from exc
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status == 429:
            raise RuntimeError("LLM rate limit exceeded (HTTP 429).") from exc
        raise RuntimeError(f"LLM API returned HTTP {status}.") from exc

    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("LLM returned an invalid response.") from exc

    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("LLM returned an empty answer.")

    return content
