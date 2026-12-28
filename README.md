# DocuMind

A document Q&A app built with Retrieval-Augmented Generation (RAG). Upload PDFs, ask questions, and get answers with filename and page citations.

## Table of Contents

- [Features](#features)
- [How It Works](#how-it-works)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Running the App](#running-the-app)
- [Limitations](#limitations)

## Features

**Documents and answers**

- Upload up to 5 PDFs at a time (10 MB each)
- Answers based on your retrieved document text, with page citations
- Says "I don't know" when it does not find enough evidence
- Handles follow-up and multi-part questions

**Accounts and privacy**

- Login and password reset
- Separate documents and history for each chat
- Search is filtered by user and chat on the backend

**Interface**

- React chat UI
- Chat renaming
- Light and dark themes

## How It Works

1. PyMuPDF extracts text from each PDF page.
2. The text is split into overlapping chunks and saved in MongoDB with its filename and page.
3. MongoDB Atlas Automated Embedding (Voyage AI `voyage-4`) creates the vectors.
4. Atlas Vector Search finds the closest chunks in the current user's chat.
5. A Groq-hosted LLM answers using those chunks and cites them.

```mermaid
flowchart LR
    subgraph Upload
        A[PDF] --> B[Extract text<br/>PyMuPDF] --> C[Overlapping chunks] --> D[(MongoDB Atlas<br/>voyage-4 embeddings)]
    end
    subgraph Ask
        E[Question] --> F[Atlas Vector Search<br/>user + chat filter] --> G[Groq LLM] --> H[Answer with citations]
    end
    D --> F
```

## Tech Stack

| Part | Tools |
| --- | --- |
| Backend | Python, FastAPI, PyMuPDF, PyMongo |
| Data and search | MongoDB Atlas, Atlas Vector Search |
| LLM | Groq API |
| Auth | JWT (PyJWT), Argon2 (pwdlib), SMTP with STARTTLS |
| Frontend | React, Vite, react-markdown |

## Getting Started

The commands below are for Windows PowerShell.

### Prerequisites

- Python
- Node.js
- A MongoDB Atlas cluster
- A Groq API key

### Installation

```powershell
git clone https://github.com/SarvaniVadavalli/DocuMind.git
cd DocuMind\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Configuration

Create `backend/.env` (see [`.env.example`](backend/.env.example)):

```env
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

> [!WARNING]
> Never commit your `.env` file. It contains secrets.

## Running the App

Run each block below from the project root (`DocuMind`).

### Development Mode

**Terminal 1: backend**

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

**Terminal 2: frontend**

```powershell
cd frontend
npm install
npm run dev
```

| Service | URL |
| --- | --- |
| App | http://localhost:5173 |
| API docs | http://127.0.0.1:8000/docs |

### Single-App Mode

FastAPI can also serve the built React app:

```powershell
cd frontend
npm install
npm run build
cd ..\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app
```

Open http://localhost:8000.

> [!IMPORTANT]
> Set `FRONTEND_URL` to `http://localhost:8000` in this mode, so password reset links point to the right place.

## Limitations

- **No OCR:** scanned pages and text inside images are not read.
- **Third-party processing:** document text is stored in MongoDB Atlas and embedded by Voyage AI. Questions and retrieved text are also sent to Groq.
- **Rate limits:** the free Atlas tier limits embedding, so some answers may be slow or fail. Try again after a minute.
- **Accuracy:** answers can be wrong, so check the cited pages.
