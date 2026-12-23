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
    data = response.json()
    return data["choices"][0]["message"]["content"]
