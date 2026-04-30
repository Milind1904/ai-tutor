import logging
import os
import threading
import traceback
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

CHARS_PER_FAKE_SECOND = 10
_active_document_jobs: set[str] = set()
_job_lock = threading.Lock()


def _extract_pdf_pages(file_path: str) -> List[str]:
    import fitz  # pymupdf
    with fitz.open(file_path) as doc:
        return [page.get_text() for page in doc]


def _extract_ppt_slides(file_path: str) -> List[str]:
    from pptx import Presentation
    prs = Presentation(file_path)
    slides = []
    for slide in prs.slides:
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    line = " ".join(run.text for run in para.runs).strip()
                    if line:
                        texts.append(line)
        slides.append(" ".join(texts))
    return slides


def _pages_to_segments(pages: List[str]) -> List[Dict[str, Any]]:
    """Convert page/slide text list to transcript-style segments with fake timestamps."""
    segments = []
    t = 0.0
    for text in pages:
        if not text.strip():
            continue
        duration = max(len(text) / CHARS_PER_FAKE_SECOND, 1.0)
        segments.append({"start": t, "end": t + duration, "text": text.strip()})
        t += duration
    return segments


def process_document_for_ai(document_id: str, file_path: str, file_type: str):
    """
    Extract text from a PDF or PPT/PPTX file, chunk it, embed it, and store in ChromaDB.
    Updates Document.status in PostgreSQL on completion.
    """
    chroma_key = f"doc_{document_id}"
    with _job_lock:
        if document_id in _active_document_jobs:
            logger.info(f"[DOC PIPELINE] Skipping duplicate ingestion request for {document_id}")
            return
        _active_document_jobs.add(document_id)

    logger.info(f"[DOC PIPELINE] Starting ingestion for document {document_id} ({file_type})")

    try:
        if file_type == "pdf":
            pages = _extract_pdf_pages(file_path)
        elif file_type in ("ppt", "pptx"):
            pages = _extract_ppt_slides(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

        pages = [p for p in pages if p.strip()]
        if not pages:
            raise ValueError("No text extracted from document")

        segments = _pages_to_segments(pages)

        from app.ai_engine.ingestion.embedder import chunk_transcript, store_embeddings
        chunks = chunk_transcript(segments)
        if not chunks:
            raise ValueError("No chunks produced from document text")

        store_embeddings(chunks, chroma_key)
        logger.info(f"[DOC PIPELINE] Stored {len(chunks)} chunks for {chroma_key}")

        _mark_document_status(document_id, "ready")

    except Exception as e:
        logger.error(f"[DOC PIPELINE] Failed for {document_id}: {e}\n{traceback.format_exc()}")
        _mark_document_status(document_id, "error")
    finally:
        with _job_lock:
            _active_document_jobs.discard(document_id)


def _mark_document_status(document_id: str, status: str):
    try:
        from app.database.base import SessionLocal
        from app.db.models import Document
        db = SessionLocal()
        try:
            row = db.query(Document).filter(Document.id == document_id).first()
            if row:
                row.status = status
                db.commit()
        finally:
            db.close()
    except Exception as e:
        logger.warning(f"[DOC PIPELINE] Could not update document status: {e}")


def resume_processing_documents():
    from app.database.base import SessionLocal
    from app.db.models import Document

    db = SessionLocal()
    try:
        pending = (
            db.query(Document)
            .filter(Document.status == "processing")
            .all()
        )
        jobs = [
            (str(row.id), row.file_path, row.file_type)
            for row in pending
        ]
    finally:
        db.close()

    if not jobs:
        return

    logger.info(f"[DOC PIPELINE] Requeueing {len(jobs)} processing document(s) on startup")
    for document_id, file_path, file_type in jobs:
        if not os.path.exists(file_path):
            logger.warning(f"[DOC PIPELINE] Missing file for {document_id}: {file_path}")
            _mark_document_status(document_id, "error")
            continue
        threading.Thread(
            target=process_document_for_ai,
            args=(document_id, file_path, file_type),
            daemon=True,
        ).start()
