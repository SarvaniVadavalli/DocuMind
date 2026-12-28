# DocuMind

A document Q&A app using Retrieval-Augmented Generation (RAG). Upload PDFs, ask questions, and get answers with filename and page citations.

## Status
- [x] FastAPI health check (`/health`, `/health/db`)
- [x] PDF text extraction (up to 5 PDFs per upload, 10 MB max each)
- [x] Page-wise chunking with overlap
- [x] Embeddings and search (ChromaDB, per-chat PDF isolation, relevance threshold & query expansion)
- [x] Grounded answers with citations and follow-up query rewriting
- [x] Multi-part question splitting and merged retrieval
- [x] React chat UI (conversations sidebar, chat renaming, per-chat file bar, light/dark themes, profile panel)
- [x] Login, registration, password reset emails, and per-user data (MongoDB + JWT)

## Tech stack
- **Backend:** Python, FastAPI, PyMuPDF, ChromaDB, Groq API, MongoDB (PyMongo), JWT (PyJWT + Argon2 via `pwdlib`), SMTP (`smtplib` with STARTTLS)
- **Frontend:** React, Vite, `react-markdown`

## Run the backend (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env` (see [backend/.env.example](backend/.env.example)):

```env
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=documind
JWT_SECRET=your_jwt_secret_here
FRONTEND_URL=http://localhost:5173
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@example.com
SMTP_APP_PASSWORD=your_app_password_here
RETRIEVAL_TOP_K=4
RETRIEVAL_MAX_DISTANCE=0.65
```

Then start the backend server:

```powershell
uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

## Run the frontend (Windows PowerShell)
```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## Limitations
- Text inside images and scanned pages is not read (no OCR).
- Questions and retrieved document text are sent to Groq.
- Answers can be wrong, so check the cited pages.
