# Task 3: Document Ingestion Service — Log

**Date:** 2026-04-30
**Base SHA:** 2cb16283691865413813b262a3ae469e3de36f58
**Final SHA:** 0d620b0

## What Was Done

- Created `backend/app/services/document_tasks.py`:
  - `_extract_pdf_pages(file_path)` — pymupdf (fitz) context manager, returns list of page strings
  - `_extract_ppt_slides(file_path)` — python-pptx, iterates shapes/text_frame/paragraphs
  - `_pages_to_segments(pages)` — fake timestamps using CHARS_PER_FAKE_SECOND=10, skips empty pages
  - `process_document_for_ai(document_id, file_path, file_type)` — full pipeline: extract → filter → segment → chunk_transcript → store_embeddings → mark status
  - `_mark_document_status(document_id, status)` — DB update isolated with its own try/except
- Created `backend/app/ai_engine/tests/test_document_ingestion.py` — 2 unit tests for `_pages_to_segments`
- Added `pymupdf>=1.24.0` and `python-pptx==0.6.23` to requirements.txt

## Spec Compliance

✅ All requirements met — verified by spec reviewer

## Code Quality Issues Found & Fixed

- **Important**: `fitz.open()` not closed → changed to `with fitz.open(file_path) as doc:` context manager
- **Important**: `db.close()` inside `try` block → moved to `finally` block to guarantee closure on commit failure

## Commits

- `feat: document ingestion service (PDF/PPT → ChromaDB)`
- `fix: close fitz document handle; guard db.close() in finally block`
