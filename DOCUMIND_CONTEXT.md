# DocuMind: Project Context

_Last updated: 25 December 2026_

## Goal
A Retrieval-Augmented Generation (RAG) app where users upload PDFs and ask questions about them.
The real goal is for me to understand, build, debug and explain a GenAI app on my own.

## Requirements
- Upload PDFs and ask questions in a chat interface
- Answer only from the user's retrieved documents
- Cite source filename and page number for every answer
- Say "I don't know" when the evidence is insufficient
- Multiple users, each with their own documents and chat history
- Strict user-level privacy, enforced on the backend

## Stack
- **Frontend:** React, Vite, `react-markdown`
- **Backend:** FastAPI (Uvicorn), PyMuPDF, ChromaDB (`all-MiniLM-L6-v2`), Groq API (`httpx`), MongoDB (`pymongo`), JWT (`PyJWT` + Argon2 via `pwdlib`), `smtplib` (STARTTLS)

## My background
- Basic Python; learning by building and reviewing line-by-line explanations
- MERN experience; basic web concepts; Git and GitHub
- Learning LLMs and RAG
- Editor: Antigravity
- LLM access: Groq API

## Design decisions
- Label retrieved chunks (`S1`, `S2`); the backend filters citations and maps labels to stored `filename` and `page`
- Every stored chunk carries `user_id` (from JWT, never from the client), `filename`, `page`, and `chunk_index`, with per-upload unique IDs so duplicate filenames do not overwrite each other
- Scanned/image-only PDFs: detect and report `pages_without_text`; no OCR in version 1
- Follow-up questions use query rewriting with the last 4 chat messages; multi-part questions split into up to 3 sub-questions, merged and deduplicated
- Chat history and conversations are stored per user in MongoDB (`conversations` and `messages` collections)
- Password resets use hashed single-use tokens (15-minute expiry), rate limiting, `password_changed_at` JWT invalidation, and background SMTP email delivery

## Roadmap
- [x] 0. Setup and health check (`/health`, `/health/db`)
- [x] 1. PDF upload and text extraction (up to 5 PDFs per request, 10 MB max each, text cleaning + header/footer removal)
- [x] 2. Chunking and overlap (1000 chars, 200 overlap, per-page)
- [x] 3. Embeddings and similarity search (ChromaDB persistent cosine collection)
- [x] 4. Grounded answers with citations, query rewriting, and multi-part splitting (Groq API)
- [x] 5. React chat UI (ChatGPT-style layout, light/dark themes, conversations sidebar, profile panel, forgot/reset password)
- [x] 6. MongoDB, JWT auth, per-user isolation, and password reset emails
- [ ] 7. Evaluation, thresholds, refusals
- [ ] 8. Reranking, hybrid search, deployment

## Current status
- Phases 0–6 implemented and verified.
- Backend modules: `main.py`, `auth.py`, `db.py`, `chunking.py`, `vector_store.py`, `rag.py`, `llm.py`, `migrate_conversations.py`.
- Frontend components: `App.jsx`, `Auth.jsx`, `Sidebar.jsx`, `Upload.jsx`, `api.js`, `App.css`.

## Next steps
1. Test the full flow end-to-end with live MongoDB, Groq, and SMTP credentials
2. Move to Phase 7: evaluation, similarity distance thresholds, and refusal tuning
3. Move to Phase 8: reranking, hybrid search, and deployment
