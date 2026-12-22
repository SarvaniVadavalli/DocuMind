# DocuMind: Project Context

_Last updated: 22 December 2026_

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
React, FastAPI (Uvicorn), PyMuPDF, ChromaDB, embedding model, LLM API, MongoDB, JWT

## My background
- Basic Python; not yet confident writing complex code alone
- MERN experience; basic web concepts; Git and GitHub
- Learning LLMs and RAG
- Editor: Antigravity
- No LLM API access yet

## Design decisions
- Label retrieved chunks (S1, S2); the backend maps labels to stored filename and page
- Every stored chunk carries user_id, filename and page number
- Scanned/image-only PDFs: detect and report; no OCR in version 1
- Embeddings can start locally through Chroma; choose a free-tier or local LLM later

## Roadmap
0. Setup and health check
1. PDF upload and text extraction
2. Chunking and overlap
3. Embeddings and similarity search
4. Grounded answers with citations
5. React chat UI
6. MongoDB, JWT, user isolation
7. Evaluation, thresholds, refusals
8. Reranking, hybrid search, deployment

## Current status
- Phase 0: FastAPI backend with GET /health created; practice /greet endpoint to be removed
- Phase 1: POST /upload implemented with Antigravity. NOT yet reviewed; test results not yet shared
- Git: push to GitHub later; only project code goes to GitHub

## Next steps
1. Share main.py and upload test results (text PDF, .txt file, scanned PDF)
2. Walk through the upload code line by line
3. Small practice exercise, then a local commit
4. Start chunking
