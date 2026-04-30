# Task 4: Documents API — Log

**Date:** 2026-04-30
**Base SHA:** 0d620b0
**Final SHA:** 5728a07

## What Was Done

- Created `backend/app/api/documents.py`:
  - `POST /documents/upload` — admin only, multipart form, saves file to `uploads/documents/`, creates DB record, dispatches background ingestion task
  - `GET /documents/` — list with optional `course_id` filter (no filter returns orphan docs)
  - `GET /documents/{doc_id}` — single doc lookup
  - `DELETE /documents/{doc_id}` — admin only, removes ChromaDB chunks by `session_id` metadata filter, deletes file from disk, removes DB record
  - `DocumentResponse` Pydantic schema with `from_attributes = True`
- Modified `backend/app/main.py`: added `documents` to import and registered router at `/documents`

## Spec Compliance

✅ All 4 endpoints present, correct auth guards, background task wiring, ChromaDB cleanup

## Code Quality

✅ Approved — no fixes needed
- ChromaDB deletion correctly uses `where={"session_id": doc.chroma_key}` matching `store_embeddings` metadata format
- UPLOAD_DIR is a relative path (matches existing project pattern in ai_tasks.py)
- list_documents returns orphan docs when no course_id filter — by design per plan

## Commits

- `feat: documents upload/list/delete API endpoints`
