# DocuMind

A document Q&A app using Retrieval-Augmented Generation (RAG). Upload PDFs, ask questions and get answers with filename and page citations.

## Status
Work in progress.

- [x] FastAPI health check
- [x] PDF text extraction
- [x] Page-wise chunking with overlap
- [x] Embeddings and search
- [x] Grounded answers with citations
- [ ] React chat UI
- [ ] Login and per-user data

## Tech stack
Current: Python, FastAPI, PyMuPDF, ChromaDB, Groq API  
Planned: React, MongoDB, JWT

## Run the backend (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env`:

```
GROQ_API_KEY=your_key_here
GROQ_MODEL=openai/gpt-oss-20b
```

Then start the server:

```powershell
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs

## Limitations
- Text inside images and scanned pages is not read (no OCR).
- Questions and retrieved document text are sent to Groq.
- Answers can be wrong, so check the cited pages.
- No login yet (single local user), so run it locally only.
