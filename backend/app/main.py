from collections import Counter
import logging
import re
from typing import Literal

import httpx
import pymupdf
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .auth import get_current_user, router as auth_router
from .chunking import chunk_pages
from .db import ping_db
from .llm import generate_answer
from .rag import build_rag_prompt, build_rewrite_prompt
from .vector_store import NoDocumentsError, search_chunks, store_chunks

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

app = FastAPI()
app.include_router(auth_router)


class SearchRequest(BaseModel):
    question: str
    top_k: int = Field(default=4, ge=1, le=10)


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class AskRequest(SearchRequest):
    history: list[HistoryMessage] = Field(default_factory=list, max_length=4)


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


@app.get("/health/db")
def health_db():
    try:
        ping_db()
    except Exception:
        logger.exception("Database health check failed")
        raise HTTPException(status_code=503, detail="Database unavailable.")
    return {"status": "ok"}


@app.post("/upload")
def upload(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    contents = file.file.read(MAX_FILE_SIZE + 1)
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large. Maximum size is 10 MB.")

    try:
        doc = pymupdf.open(stream=contents, filetype="pdf")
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
        store_chunks(user_id=current_user["id"], filename=file.filename, chunks=chunks)
    except Exception:
        logger.exception("Failed to store document chunks")
        raise HTTPException(status_code=500, detail="Failed to store document chunks.")

    return {
        "filename": file.filename,
        "chunks": chunks,
        "pages_without_text": pages_without_text,
    }


def _run_search(payload: SearchRequest, user_id: str) -> tuple[str, list[dict]]:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        results = search_chunks(user_id=user_id, question=question, top_k=payload.top_k)
    except NoDocumentsError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception:
        logger.exception("Search failed")
        raise HTTPException(status_code=500, detail="Search failed.")

    return question, results


@app.post("/search")
def search(
    payload: SearchRequest,
    current_user: dict = Depends(get_current_user),
):
    _, results = _run_search(payload, current_user["id"])
    return {"results": results}


@app.post("/ask/preview")
def ask_preview(
    payload: SearchRequest,
    current_user: dict = Depends(get_current_user),
):
    question, results = _run_search(payload, current_user["id"])
    prompt, sources = build_rag_prompt(question=question, chunks=results)
    return {"prompt": prompt, "sources": sources}


def _filter_cited_sources(answer: str, sources: list[dict]) -> tuple[str, list[dict]]:
    """Keep only valid cited labels in answer and return their matching sources."""
    source_by_label = {source["label"]: source for source in sources}
    cited_sources = []
    seen = set()

    def _replace_match(match: re.Match) -> str:
        labels = re.findall(r"S\d+", match.group(1))
        kept = []
        for label in labels:
            if label in source_by_label:
                kept.append(label)
                if label not in seen:
                    seen.add(label)
                    cited_sources.append(source_by_label[label])
        if not kept:
            return ""
        return "[" + ", ".join(kept) + "]"

    cleaned_answer = re.sub(r"\[(S\d+(?:\s*,\s*S\d+)*)\]", _replace_match, answer)
    cleaned_answer = re.sub(r" +([.,;:!?])", r"\1", cleaned_answer)
    cleaned_answer = re.sub(r" {2,}", " ", cleaned_answer).strip()
    return cleaned_answer, cited_sources


@app.post("/ask")
def ask(
    payload: AskRequest,
    current_user: dict = Depends(get_current_user),
):
    original_question = payload.question.strip()
    if not original_question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    search_question = original_question
    if payload.history:
        rewrite_prompt = build_rewrite_prompt(
            question=original_question,
            history=[item.model_dump() for item in payload.history],
        )
        try:
            rewritten = generate_answer(rewrite_prompt).strip()
            if rewritten:
                search_question = rewritten
            logger.info("Rewritten question: %s", search_question)
        except Exception:
            logger.warning("Question rewrite failed; using original question", exc_info=True)

    search_payload = SearchRequest(question=search_question, top_k=payload.top_k)
    try:
        question, results = _run_search(search_payload, current_user["id"])
    except HTTPException as exc:
        if exc.status_code == 404:
            return {"answer": "I don't know", "sources": []}
        raise
    if not results:
        return {"answer": "I don't know", "sources": []}
    prompt, sources = build_rag_prompt(question=question, chunks=results)
    try:
        answer = generate_answer(prompt)
    except httpx.TimeoutException:
        logger.exception("LLM request timed out")
        raise HTTPException(status_code=504, detail="The answer service timed out. Please try again.")
    except httpx.RequestError:
        logger.exception("LLM connection failed")
        raise HTTPException(status_code=503, detail="Could not reach the answer service. Please try again.")
    except httpx.HTTPStatusError as exc:
        logger.exception("LLM API returned an error")
        if exc.response.status_code == 429:
            raise HTTPException(status_code=503, detail="The answer service is busy. Please try again shortly.")
        raise HTTPException(status_code=502, detail="Failed to generate answer.")
    except Exception:
        logger.exception("LLM call failed")
        raise HTTPException(status_code=502, detail="Failed to generate answer.")
    answer, cited_sources = _filter_cited_sources(answer, sources)
    return {"answer": answer, "sources": cited_sources}
