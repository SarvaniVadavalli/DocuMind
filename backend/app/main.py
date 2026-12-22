import fitz
from fastapi import FastAPI, File, HTTPException, UploadFile

from .chunking import chunk_pages

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

app = FastAPI()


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
            text = page.get_text().strip()
            pages.append({"page": index, "text": text})

    if not any(page["text"] for page in pages):
        raise HTTPException(status_code=400, detail="PDF contains no extractable text.")

    chunks = chunk_pages(file.filename, pages)
    return {"filename": file.filename, "chunks": chunks}
