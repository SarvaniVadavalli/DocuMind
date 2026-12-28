from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import re
from typing import Annotated, Literal

import httpx
import pymupdf
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from pymongo import ReturnDocument

from .auth import get_current_user, router as auth_router
from .chunking import chunk_pages
from .db import (
    get_conversations_collection,
    get_messages_collection,
    get_users_collection,
    ping_db,
)
from .llm import generate_answer
from .query_expansion import expand_query
from .rag import build_rag_prompt, build_rewrite_prompt, build_split_prompt
from .vector_store import (
    NoDocumentsError,
    list_chat_files,
    search_chunks,
    store_chunks,
)

logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_UPLOAD_FILES = 5

app = FastAPI()
app.include_router(auth_router)


@app.middleware("http")
async def strip_api_prefix(request: Request, call_next):
    path = request.scope.get("path", "")
    if path == "/api" or path.startswith("/api/"):
        stripped = path[4:] or "/"
        request.scope["path"] = stripped
        if "raw_path" in request.scope:
            request.scope["raw_path"] = stripped.encode("utf-8")
    return await call_next(request)


class SearchRequest(BaseModel):
    question: str
    top_k: int | None = Field(default=None, ge=1, le=10)
    conversation_id: str


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class AskRequest(SearchRequest):
    history: list[HistoryMessage] = Field(default_factory=list, max_length=4)
    conversation_id: str | None = None


class RenameChatRequest(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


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


@app.get("/me")
def get_profile(current_user: dict = Depends(get_current_user)):
    try:
        users = get_users_collection()
        user = users.find_one(
            {"_id": ObjectId(current_user["id"])},
            {"email": 1, "name": 1, "created_at": 1},
        )
    except Exception:
        logger.exception("Failed to load user profile")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

    profile = {"email": user["email"]}
    if user.get("name"):
        profile["name"] = user["name"]
    if user.get("created_at") is not None:
        profile["joined_at"] = user["created_at"]
    return profile


def _extract_and_chunk_pdf(file: UploadFile) -> tuple[dict, list[dict] | None]:
    filename = file.filename or "unknown"
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return {"filename": filename, "status": "error", "reason": "Only PDF files are allowed."}, None

    contents = file.file.read(MAX_FILE_SIZE + 1)
    if len(contents) > MAX_FILE_SIZE:
        return {"filename": filename, "status": "error", "reason": "File too large. Maximum size is 10 MB."}, None

    try:
        doc = pymupdf.open(stream=contents, filetype="pdf")
    except Exception:
        return {"filename": filename, "status": "error", "reason": "Invalid or corrupt PDF file."}, None

    with doc:
        if doc.needs_pass:
            return {"filename": filename, "status": "error", "reason": "Password-protected PDFs are not supported."}, None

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
        return {"filename": filename, "status": "error", "reason": "PDF contains no extractable text."}, None

    chunks = chunk_pages(filename, pages)
    return {
        "filename": filename,
        "status": "ok",
        "chunks_count": len(chunks),
        "pages_without_text": pages_without_text,
    }, chunks


@app.post("/upload")
def upload(
    files: list[UploadFile] = File(...),
    conversation_id: str | None = Form(default=None),
    current_user: dict = Depends(get_current_user),
):
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")
    if len(files) > MAX_UPLOAD_FILES:
        raise HTTPException(
            status_code=400,
            detail=f"You can upload at most {MAX_UPLOAD_FILES} files at a time.",
        )

    if conversation_id is not None:
        _get_user_conversation(conversation_id, current_user["id"])

    extracted = [_extract_and_chunk_pdf(file) for file in files]
    first_valid_name = next(
        (stub["filename"] for stub, chunks in extracted if chunks is not None),
        None,
    )

    if conversation_id is None and first_valid_name is not None:
        conversation_id = _create_conversation(current_user["id"], first_valid_name)

    results = []
    for stub, chunks in extracted:
        if chunks is not None and conversation_id is not None:
            try:
                store_chunks(
                    user_id=current_user["id"],
                    chat_id=conversation_id,
                    filename=stub["filename"],
                    chunks=chunks,
                )
            except Exception:
                logger.exception("Failed to store document chunks")
                stub = {
                    "filename": stub["filename"],
                    "status": "error",
                    "reason": "Failed to store document chunks.",
                }
        results.append(stub)

    return {"results": results, "conversation_id": conversation_id}


def _run_search(payload: SearchRequest, user_id: str) -> tuple[str, list[dict]]:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    _get_user_conversation(payload.conversation_id, user_id)
    top_k = payload.top_k if payload.top_k is not None else _get_retrieval_top_k()
    try:
        results = search_chunks(
            user_id=user_id,
            chat_id=payload.conversation_id,
            question=question,
            top_k=top_k,
        )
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


def _get_user_conversation(conversation_id: str, user_id: str) -> dict:
    try:
        object_id = ObjectId(conversation_id)
    except InvalidId:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    try:
        conversations = get_conversations_collection()
        conv = conversations.find_one({"_id": object_id, "user_id": user_id})
    except Exception:
        logger.exception("Failed to look up conversation")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conv


def _create_conversation(user_id: str, title: str) -> str:
    now = datetime.now(timezone.utc)
    try:
        conversations = get_conversations_collection()
        result = conversations.insert_one(
            {
                "user_id": user_id,
                "title": title[:40],
                "created_at": now,
                "updated_at": now,
            }
        )
        return str(result.inserted_id)
    except Exception:
        logger.exception("Failed to create conversation")
        raise HTTPException(status_code=503, detail="Database unavailable.")


def _save_chat_turn(
    user_id: str,
    conversation_id: str,
    question: str,
    answer: str,
    sources: list[dict],
) -> None:
    """Save a user question and assistant answer; log and continue on DB failure."""
    now = datetime.now(timezone.utc)
    try:
        messages = get_messages_collection()
        messages.insert_many(
            [
                {
                    "user_id": user_id,
                    "conversation_id": conversation_id,
                    "role": "user",
                    "text": question,
                    "sources": [],
                    "created_at": now,
                },
                {
                    "user_id": user_id,
                    "conversation_id": conversation_id,
                    "role": "assistant",
                    "text": answer,
                    "sources": sources,
                    "created_at": now + timedelta(microseconds=1),
                },
            ]
        )
        get_conversations_collection().update_one(
            {"_id": ObjectId(conversation_id), "user_id": user_id},
            {"$set": {"updated_at": now}},
        )
    except Exception:
        logger.exception("Failed to save chat history")


@app.get("/conversations")
def list_conversations(current_user: dict = Depends(get_current_user)):
    try:
        conversations = get_conversations_collection()
        docs = list(
            conversations.find({"user_id": current_user["id"]}).sort("updated_at", -1)
        )
    except Exception:
        logger.exception("Failed to list conversations")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    return {
        "conversations": [
            {
                "id": str(doc["_id"]),
                "title": doc["title"],
                "created_at": doc["created_at"],
                "updated_at": doc["updated_at"],
            }
            for doc in docs
        ]
    }


@app.patch("/chats/{chat_id}")
def rename_chat(
    chat_id: str,
    payload: RenameChatRequest,
    current_user: dict = Depends(get_current_user),
):
    try:
        object_id = ObjectId(chat_id)
    except InvalidId:
        raise HTTPException(status_code=404, detail="Chat not found.")

    try:
        conversations = get_conversations_collection()
        updated = conversations.find_one_and_update(
            {"_id": object_id, "user_id": current_user["id"]},
            {"$set": {"title": payload.title}},
            return_document=ReturnDocument.AFTER,
        )
    except Exception:
        logger.exception("Failed to rename chat")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    if updated is None:
        raise HTTPException(status_code=404, detail="Chat not found.")

    return {
        "id": str(updated["_id"]),
        "title": updated["title"],
        "created_at": updated["created_at"],
        "updated_at": updated["updated_at"],
    }


@app.get("/conversations/{conversation_id}/messages")
def conversation_messages(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
):
    _get_user_conversation(conversation_id, current_user["id"])
    try:
        messages = get_messages_collection()
        docs = list(
            messages.find(
                {
                    "conversation_id": conversation_id,
                    "user_id": current_user["id"],
                }
            ).sort("created_at", 1)
        )
    except Exception:
        logger.exception("Failed to load conversation messages")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    return {
        "messages": [
            {
                "id": str(doc["_id"]),
                "role": doc["role"],
                "text": doc["text"],
                "sources": doc.get("sources", []),
            }
            for doc in docs
        ]
    }


@app.get("/conversations/{conversation_id}/files")
def conversation_files(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
):
    _get_user_conversation(conversation_id, current_user["id"])
    try:
        files = list_chat_files(current_user["id"], conversation_id)
    except Exception:
        logger.exception("Failed to list conversation files")
        raise HTTPException(status_code=500, detail="Failed to list conversation files.")
    return {"files": files}


@app.get("/chat/history")
def chat_history(current_user: dict = Depends(get_current_user)):
    try:
        messages = get_messages_collection()
        recent = list(
            messages.find({"user_id": current_user["id"]})
            .sort("created_at", -1)
            .limit(50)
        )
    except Exception:
        logger.exception("Failed to load chat history")
        raise HTTPException(status_code=503, detail="Database unavailable.")

    recent.reverse()
    return {
        "messages": [
            {
                "id": str(doc["_id"]),
                "role": doc["role"],
                "text": doc["text"],
                "sources": doc.get("sources", []),
            }
            for doc in recent
        ]
    }


def _split_question(question: str) -> list[str]:
    """Split a question into at most 3 standalone sub-questions; fall back on error."""
    try:
        raw = generate_answer(build_split_prompt(question)).strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            parts = [str(item).strip() for item in parsed if str(item).strip()]
            if parts:
                return parts[:3]
    except Exception:
        logger.warning("Question split failed; using original question", exc_info=True)
    return [question]


def _get_retrieval_top_k() -> int:
    raw = os.getenv("RETRIEVAL_TOP_K", "").strip()
    if not raw:
        return 4
    value = int(raw)
    if value <= 0:
        raise ValueError("RETRIEVAL_TOP_K must be a positive integer.")
    return value

def _get_max_distance() -> float:
    raw = os.getenv("RETRIEVAL_MAX_DISTANCE", "").strip()
    if not raw:
        return 0.65

    try:
        value = float(raw)
    except ValueError:
        raise ValueError("RETRIEVAL_MAX_DISTANCE must be a number.")

    if value <= 0:
        raise ValueError("RETRIEVAL_MAX_DISTANCE must be greater than 0.")

    return value


def _retrieve_for_subquestions(
    sub_questions: list[str],
    user_id: str,
    chat_id: str,
    top_k: int,
) -> list[dict]:
    """Retrieve chunks for each sub-question, filter by distance, and merge without duplicates."""
    max_distance = _get_max_distance()
    per_question_results = []
    for sub_q in sub_questions:
        try:
            chunks = search_chunks(
                user_id=user_id,
                chat_id=chat_id,
                question=sub_q,
                top_k=top_k,
            )
        except NoDocumentsError:
            raise
        except Exception:
            logger.exception("Search failed")
            raise HTTPException(status_code=500, detail="Search failed.")

        if max_distance is not None:
            chunks = [chunk for chunk in chunks if chunk["distance"] <= max_distance]
        per_question_results.append(chunks)

    merged = []
    seen = set()
    max_len = max((len(r) for r in per_question_results), default=0)
    for i in range(max_len):
        for results in per_question_results:
            if i >= len(results):
                continue
            chunk = results[i]
            key = (chunk["filename"], chunk["page"], chunk["text"])
            if key not in seen:
                seen.add(key)
                merged.append(chunk)

    return merged


@app.post("/ask")
def ask(
    payload: AskRequest,
    current_user: dict = Depends(get_current_user),
):
    original_question = payload.question.strip()
    if not original_question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    if payload.conversation_id is not None:
        _get_user_conversation(payload.conversation_id, current_user["id"])
        conversation_id = payload.conversation_id
    else:
        conversation_id = _create_conversation(current_user["id"], original_question)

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

    top_k = payload.top_k if payload.top_k is not None else _get_retrieval_top_k()
    search_question = expand_query(search_question)
    sub_questions = _split_question(search_question)
    try:
        results = _retrieve_for_subquestions(
            sub_questions=sub_questions,
            user_id=current_user["id"],
            chat_id=conversation_id,
            top_k=top_k,
        )
    except NoDocumentsError:
        refusal = "Upload a PDF first"
        _save_chat_turn(
            current_user["id"], conversation_id, original_question, refusal, []
        )
        return {
            "answer": refusal,
            "sources": [],
            "conversation_id": conversation_id,
        }
    if not results:
        refusal = "I don't know based on your documents."
        _save_chat_turn(
            current_user["id"], conversation_id, original_question, refusal, []
        )
        return {
            "answer": refusal,
            "sources": [],
            "conversation_id": conversation_id,
        }
    prompt, sources = build_rag_prompt(question=search_question, chunks=results)
    try:
        answer = generate_answer(prompt)
    except httpx.TimeoutException:
        logger.exception("LLM request timed out")
        raise HTTPException(status_code=504, detail="The answer service timed out. Please try again.")
    except httpx.RequestError:
        logger.exception("LLM connection failed")
        raise HTTPException(status_code=503, detail="Could not reach the answer service. Please try again.")
    except httpx.HTTPStatusError as exc:
        provider_msg = ""
        try:
            err_data = exc.response.json()
            if isinstance(err_data, dict):
                err_obj = err_data.get("error")
                if isinstance(err_obj, dict) and err_obj.get("message"):
                    provider_msg = str(err_obj["message"])
        except Exception:
            pass
        if not provider_msg:
            provider_msg = exc.response.text[:300]
        print(
            f"LLM error: type={type(exc).__name__} status={exc.response.status_code} message={provider_msg}",
            flush=True,
        )
        logger.exception("LLM API returned an error")
        if exc.response.status_code == 429:
            raise HTTPException(status_code=503, detail="The answer service is busy. Please try again shortly.")
        raise HTTPException(status_code=502, detail="Failed to generate answer.")
    except Exception:
        logger.exception("LLM call failed")
        raise HTTPException(status_code=502, detail="Failed to generate answer.")
    answer, cited_sources = _filter_cited_sources(answer, sources)
    _save_chat_turn(
        current_user["id"], conversation_id, original_question, answer, cited_sources
    )
    return {
        "answer": answer,
        "sources": cited_sources,
        "conversation_id": conversation_id,
    }


FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
