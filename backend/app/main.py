import fitz
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .chunking import chunk_pages
from .rag import build_rag_prompt
from .vector_store import search_chunks, store_chunks

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
USER_ID = "local_user"

app = FastAPI()


class SearchRequest(BaseModel):
    question: str
    top_k: int = Field(default=4, ge=1, le=10)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    contents = await file.read()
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
            text = page.get_text("text", sort=True).replace("\u0000", "").strip()
            pages.append({"page": index, "text": text})

    if not any(page["text"] for page in pages):
        raise HTTPException(status_code=400, detail="PDF contains no extractable text.")

    chunks = chunk_pages(file.filename, pages)
    try:
        store_chunks(user_id=USER_ID, filename=file.filename, chunks=chunks)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to store document chunks: {exc}")

    return {"filename": file.filename, "chunks": chunks}


def _run_search(payload: SearchRequest) -> tuple[str, list[dict]]:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    try:
        results = search_chunks(user_id=USER_ID, question=question, top_k=payload.top_k)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Search failed: {exc}")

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
