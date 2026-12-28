# DocuMind

A document Q&A app built with Retrieval-Augmented Generation (RAG). Upload PDFs, ask questions, and get answers with filename and page citations.

## Features

- Upload up to 5 PDFs at a time (10 MB each)
- Answers based on your retrieved document text, with page citations
- Says "I don't know" when it does not find enough evidence
- Follow-up and multi-part questions
- Separate documents and history for each chat
- Accounts with login and password reset; search is filtered by user and chat on the backend
- React chat UI with chat renaming and light/dark themes

## How it works

1. PyMuPDF extracts text from each PDF page.
2. The text is split into overlapping chunks and saved in MongoDB with its filename and page.
3. MongoDB Atlas Automated Embedding (Voyage AI `voyage-4`) creates the vectors.
4. Atlas Vector Search finds the closest chunks in the current user's chat.
5. A Groq-hosted LLM answers using those chunks and cites them.

## Tech stack

| Part | Tools |
|---|---|
| Backend | Python, FastAPI, PyMuPDF, PyMongo |
| Data and search | MongoDB Atlas, Atlas Vector Search |
| LLM | Groq API |
| Auth | JWT (PyJWT), Argon2 (`pwdlib`), SMTP with STARTTLS |
| Frontend | React, Vite, `react-markdown` |

## Setup (Windows PowerShell)

You need Python, Node.js, a MongoDB Atlas cluster and a Groq API key.

```powershell
git clone https://github.com/SarvaniVadavalli/DocuMind.git
cd DocuMind\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env` (see [.env.example](backend/.env.example)):

```
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>/
MONGODB_DB=documind
JWT_SECRET=your_long_random_secret
FRONTEND_URL=http://localhost:5173
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@example.com
SMTP_APP_PASSWORD=your_app_password_here
RETRIEVAL_TOP_K=4
RETRIEVAL_MAX_DISTANCE=0.65
```

## Run in development

Backend:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. API docs are at http://127.0.0.1:8000/docs.

## Run as a single app

FastAPI can serve the built React app:

```powershell
cd frontend
npm install
npm run build
cd ..\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app
```

Open http://localhost:8000. Set `FRONTEND_URL` to this address so password reset links point to it.

## Limitations

- Scanned pages and text inside images are not read (no OCR).
- Document text is stored in MongoDB Atlas and embedded by Voyage AI. Questions and retrieved text are also sent to Groq.
- The free Atlas tier has embedding rate limits, so some answers may be slow or fail. Try again after a minute.
- Answers can be wrong, so check the cited pages.
