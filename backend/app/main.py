from collections import Counter
import logging
import re

import fitz
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .chunking import chunk_pages
from .llm import generate_answer
from .rag import build_rag_prompt
from .vector_store import NoDocumentsError, search_chunks, store_chunks

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
USER_ID = "local_user"

app = FastAPI()


class SearchRequest(BaseModel):
    question: str
    top_k: int = Field(default=4, ge=1, le=10)


def _clean_page_text(text: str) -> str:
    """Remove null bytes, collapse horizontal whitespace, and drop empty lines."""
    text = text.replace("\u0000", "")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _remove_repeated_lines(pages: list[dict]) -> list[dict]:
    """Remove lines appearing on more than half of the pages and at least 3 pages."""
    total_pages = len(pages)
    line_counts = Counter()
    for page in pages:
        unique_lines = set(page["text"].splitlines())
        line_counts.update(unique_lines)

    repeated_lines = {
        line
        for line, count in line_counts.items()
        if count >= 3 and count > total_pages / 2
    }
    if not repeated_lines:
        return pages

    cleaned_pages = []
    for page in pages:
        kept_lines = [
            line for line in page["text"].splitlines()
            if line not in repeated_lines
        ]
        cleaned_pages.append({"page": page["page"], "text": "\n".join(kept_lines)})
    return cleaned_pages


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload")
def upload(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    contents = file.file.read(MAX_FILE_SIZE + 1)
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large. Maximum size is 10 MB.")

    try:
        doc = fitz.open(stream=contents, filetype="pdf")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or corrupt PDF file.")

    with doc:
        if doc.needs_pass:
            raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.")

        pages = []
        for index, page in enumerate(doc, start=1):
            text = _clean_page_text(page.get_text("text", sort=True))
            pages.append({"page": index, "text": text})

    pages = _remove_repeated_lines(pages)

    pages_without_text = []
    for page in pages:
        if not page["text"]:
            pages_without_text.append(page["page"])

    if not any(page["text"] for page in pages):
        raise HTTPException(status_code=400, detail="PDF contains no extractable text.")

    chunks = chunk_pages(file.filename, pages)
    try:
        store_chunks(user_id=USER_ID, filename=file.filename, chunks=chunks)
    except Exception:
        logger.exception("Failed to store document chunks")
        raise HTTPException(status_code=500, detail="Failed to store document chunks.")

    return {
        "filename": file.filename,
        "chunks": chunks,
        "pages_without_text": pages_without_text,
    }


def _run_search(payload: SearchRequest) -> tuple[str, list[dict]]:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        results = search_chunks(user_id=USER_ID, question=question, top_k=payload.top_k)
    except NoDocumentsError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        logger.exception("Search failed")
        raise HTTPException(status_code=500, detail="Search failed.")

    return question, results


@app.post("/search")
def search(payload: SearchRequest):
    _, results = _run_search(payload)
    return {"results": results}


@app.post("/ask/preview")
def ask_preview(payload: SearchRequest):
    question, results = _run_search(payload)
    prompt, sources = build_rag_prompt(question=question, chunks=results)
    return {"prompt": prompt, "sources": sources}


@app.post("/ask")
def ask(payload: SearchRequest):
    question, results = _run_search(payload)
    prompt, sources = build_rag_prompt(question=question, chunks=results)
    try:
        answer = generate_answer(prompt)
    except Exception:
        logger.exception("LLM call failed")
        raise HTTPException(status_code=502, detail="Failed to generate answer.")
    return {"answer": answer, "sources": sources}
