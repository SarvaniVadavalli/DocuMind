# DocuMind

A document Q&A app using Retrieval-Augmented Generation (RAG).
The goal: upload PDFs, ask questions and get answers with filename and page citations.

## Status
Work in progress.
- [x] FastAPI health check
- [x] PDF text extraction
- [x] Page-wise chunking with overlap
- [x] Embeddings and search
- [ ] Grounded answers with citations
- [ ] React chat UI
- [ ] Login and per-user data

## Tech stack
Current: Python, FastAPI, PyMuPDF, ChromaDB
Planned: an LLM API, React, MongoDB, JWT

## Run the backend (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/docs

## Limitations
- Scanned (image-only) PDFs are not supported.
- No login/authentication yet (uses a single local user), so run it locally only.
