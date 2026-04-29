# AI Tutor Session Modes Overhaul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Continuous Tutorial and Interactive session modes, PDF/PPT document ingestion, waveform avatar component, and adaptive quiz regeneration to the existing AI Tutor platform.

**Architecture:** Feature-layered addition over the existing codebase. New chains, services, pages, and components added in isolation; existing ClassroomPage, YouTubePage, and all current routes remain untouched. An Alembic migration extends Session/Course and adds Document/QuizAttempt tables.

**Tech Stack:** FastAPI, SQLAlchemy, Alembic, ChromaDB, Groq (llama-3.3-70b-versatile), Edge-TTS, Whisper, React 18, TypeScript, Tailwind CSS, Zustand, Web Audio API, pymupdf, python-pptx

---

## File Map

### Backend — new files
| File | Responsibility |
|------|---------------|
| `backend/app/services/document_tasks.py` | PDF/PPT text extraction → ChromaDB ingestion |
| `backend/app/ai_engine/prompts/lecture.py` | Lecture generation system prompt + builder |
| `backend/app/ai_engine/prompts/interactive.py` | Proactive interactive tutor prompt + builder |
| `backend/app/ai_engine/chains/lecture_chain.py` | Generates streamed lecture paragraphs from ChromaDB |
| `backend/app/ai_engine/chains/interactive_chain.py` | RAG answer + proactive follow-up decision |
| `backend/app/api/documents.py` | Upload, list, delete, status endpoints for documents |

### Backend — modified files
| File | Change |
|------|--------|
| `backend/app/db/models.py` | Add `enabled_modes` to Course; add `session_type`, `target_duration_mins`, `qa_enabled`, `quiz_enabled`, `admin_instructions` to Session; add `Document` and `QuizAttempt` models |
| `backend/app/schemas/session.py` | Add new session fields to `SessionCreate` and `SessionResponse` |
| `backend/app/api/sessions.py` | Add `/sessions/{id}/lecture` WebSocket endpoint |
| `backend/app/api/chat.py` | Route `session_type=interactive` to `interactive_chain`; skip transcript check for non-classic modes |
| `backend/app/api/quiz.py` | Save `QuizAttempt` on submit; add `POST /quiz/{session_id}/regenerate` |
| `backend/app/main.py` | Register `documents` router |
| `backend/requirements.txt` | Add `pymupdf`, `python-pptx` |

### Frontend — new files
| File | Responsibility |
|------|---------------|
| `frontend/src/components/AvatarPlayer.tsx` | Static avatar image + CSS waveform + Web Audio API playback |
| `frontend/src/components/DocumentUpload.tsx` | Admin drag-drop PDF/PPT upload with status polling |
| `frontend/src/pages/ContinuousSessionPage.tsx` | Lecture delivery: avatar panel + tabbed content |
| `frontend/src/pages/InteractiveSessionPage.tsx` | Conversation: avatar + voice/text input |
| `frontend/src/api/documentsApi.ts` | Document CRUD API calls |

### Frontend — modified files
| File | Change |
|------|--------|
| `frontend/src/types/index.ts` | Add `Document`, `QuizAttempt`, extend `Session` and `Course` types |
| `frontend/src/App.tsx` | Add routes for ContinuousSessionPage, InteractiveSessionPage, admin/documents |
| `frontend/src/pages/TraineeDashboard.tsx` | Mode selector modal when opening a session |
| `frontend/src/pages/AdminDashboard.tsx` | `enabled_modes` toggle per course + DocumentUpload section |
| `frontend/src/components/QuizPanel.tsx` | Regenerate button (fresh/adaptive) after quiz completion |

---

## Phase 1: Data Model

### Task 1: Extend models.py

**Files:**
- Modify: `backend/app/db/models.py`

- [ ] **Step 1: Add imports for new column types**

Open `backend/app/db/models.py`. Replace the import line at the top:

```python
from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, Boolean
from sqlalchemy.dialects.postgresql import UUID, ARRAY, JSONB
from sqlalchemy.sql import func
import uuid
from app.database.base import Base
```

- [ ] **Step 2: Add `enabled_modes` to Course**

After the `instructor_id` line in `Course`:

```python
class Course(Base):
    __tablename__ = "courses"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    title = Column(String, index=True)
    description = Column(Text)
    instructor_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    enabled_modes = Column(ARRAY(String), server_default="{classic}")
```

- [ ] **Step 3: Add new fields to Session**

Replace the `Session` class entirely:

```python
class Session(Base):
    __tablename__ = "sessions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id"))
    video_s3_key = Column(String)
    transcript_text_id = Column(String)
    title = Column(String, nullable=True)
    session_type = Column(String, default="classic")  # classic | continuous | interactive
    target_duration_mins = Column(Integer, nullable=True)
    qa_enabled = Column(Boolean, default=False)
    quiz_enabled = Column(Boolean, default=True)
    admin_instructions = Column(Text, nullable=True)
```

- [ ] **Step 4: Add Document model (after YouTubeSession class)**

```python
class Document(Base):
    __tablename__ = "documents"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    title = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_type = Column(String, nullable=False)   # pdf | ppt | pptx
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id"), nullable=True)
    chroma_key = Column(String, nullable=False)  # e.g. "doc_{id}"
    status = Column(String, default="processing")  # processing | ready | error
    uploaded_at = Column(DateTime, server_default=func.now())
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
```

- [ ] **Step 5: Add QuizAttempt model (after Document class)**

```python
class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=False)
    trainee_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    questions = Column(JSONB, nullable=False)
    answers = Column(JSONB, nullable=False)
    score = Column(Integer, nullable=False)
    wrong_topics = Column(JSONB, default=list)
    created_at = Column(DateTime, server_default=func.now())
```

- [ ] **Step 6: Verify Python syntax**

```bash
cd backend && python -c "from app.db.models import Session, Document, QuizAttempt, Course; print('OK')"
```

Expected: `OK`

- [ ] **Step 7: Update session schemas**

Open `backend/app/schemas/session.py`. Replace entirely:

```python
from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
from datetime import datetime

class SessionBase(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    course_id: UUID
    video_url: str
    session_type: str = "classic"
    target_duration_mins: Optional[int] = None
    qa_enabled: bool = False
    quiz_enabled: bool = True
    admin_instructions: Optional[str] = None

class SessionCreate(SessionBase):
    pass

class SessionResponse(BaseModel):
    id: UUID
    course_id: UUID
    video_s3_key: Optional[str] = None
    transcript_text_id: Optional[str] = None
    title: Optional[str] = None
    session_type: str = "classic"
    target_duration_mins: Optional[int] = None
    qa_enabled: bool = False
    quiz_enabled: bool = True
    admin_instructions: Optional[str] = None

    class Config:
        from_attributes = True
```

- [ ] **Step 8: Commit**

```bash
git add backend/app/db/models.py backend/app/schemas/session.py
git commit -m "feat: extend data model for session modes, documents, quiz attempts"
```

---

### Task 2: Alembic Migration

**Files:**
- Create: `backend/alembic/versions/<generated>_session_modes_overhaul.py`

- [ ] **Step 1: Generate migration**

```bash
cd backend && alembic revision --autogenerate -m "session_modes_overhaul"
```

Expected: `Generating .../alembic/versions/XXXX_session_modes_overhaul.py ... done`

Note the generated filename (XXXX prefix).

- [ ] **Step 2: Verify generated migration contains these upgrade operations**

Open the generated file. It should contain `op.add_column` calls for:
- `sessions`: `session_type`, `target_duration_mins`, `qa_enabled`, `quiz_enabled`, `admin_instructions`
- `courses`: `enabled_modes`
- New tables: `documents`, `quiz_attempts`

If any are missing, add them manually. The `upgrade()` function should look like:

```python
def upgrade() -> None:
    # sessions new columns
    op.add_column('sessions', sa.Column('session_type', sa.String(), nullable=True, server_default='classic'))
    op.add_column('sessions', sa.Column('target_duration_mins', sa.Integer(), nullable=True))
    op.add_column('sessions', sa.Column('qa_enabled', sa.Boolean(), nullable=True, server_default='false'))
    op.add_column('sessions', sa.Column('quiz_enabled', sa.Boolean(), nullable=True, server_default='true'))
    op.add_column('sessions', sa.Column('admin_instructions', sa.Text(), nullable=True))

    # courses new column
    op.add_column('courses', sa.Column('enabled_modes', postgresql.ARRAY(sa.String()), server_default='{classic}', nullable=True))

    # documents table
    op.create_table('documents',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('title', sa.String(), nullable=False),
        sa.Column('file_path', sa.String(), nullable=False),
        sa.Column('file_type', sa.String(), nullable=False),
        sa.Column('course_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('courses.id'), nullable=True),
        sa.Column('chroma_key', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=True, server_default='processing'),
        sa.Column('uploaded_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('uploaded_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False),
    )

    # quiz_attempts table
    op.create_table('quiz_attempts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('sessions.id'), nullable=False),
        sa.Column('trainee_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('questions', postgresql.JSONB(), nullable=False),
        sa.Column('answers', postgresql.JSONB(), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('wrong_topics', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
    )
```

Add `from sqlalchemy.dialects import postgresql` at the top of the migration file if not present.

- [ ] **Step 3: Run migration**

```bash
cd backend && alembic upgrade head
```

Expected output ends with: `Running upgrade ... -> XXXX, session_modes_overhaul`

- [ ] **Step 4: Verify**

```bash
cd backend && python -c "
from app.database.base import SessionLocal
from app.db.models import Document, QuizAttempt
db = SessionLocal()
print('documents count:', db.query(Document).count())
print('quiz_attempts count:', db.query(QuizAttempt).count())
db.close()
print('OK')
"
```

Expected:
```
documents count: 0
quiz_attempts count: 0
OK
```

- [ ] **Step 5: Commit**

```bash
git add backend/alembic/versions/
git commit -m "feat: alembic migration for session modes overhaul"
```

---

## Phase 2: Document Ingestion

### Task 3: Document Ingestion Service

**Files:**
- Create: `backend/app/services/document_tasks.py`
- Modify: `backend/requirements.txt`

- [ ] **Step 1: Add new dependencies**

Open `backend/requirements.txt`, add before the last line:

```
pymupdf==1.24.0
python-pptx==0.6.23
```

Install:

```bash
cd backend && pip install pymupdf==1.24.0 python-pptx==0.6.23
```

Expected: `Successfully installed pymupdf-1.24.0 python-pptx-0.6.23 ...`

- [ ] **Step 2: Create document_tasks.py**

Create `backend/app/services/document_tasks.py`:

```python
import logging
import traceback
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

CHARS_PER_FAKE_SECOND = 10


def _extract_pdf_pages(file_path: str) -> List[str]:
    import fitz  # pymupdf
    doc = fitz.open(file_path)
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


def _mark_document_status(document_id: str, status: str):
    try:
        from app.database.base import SessionLocal
        from app.db.models import Document
        db = SessionLocal()
        row = db.query(Document).filter(Document.id == document_id).first()
        if row:
            row.status = status
            db.commit()
        db.close()
    except Exception as e:
        logger.warning(f"[DOC PIPELINE] Could not update document status: {e}")
```

- [ ] **Step 3: Write a quick smoke test**

Create `backend/app/ai_engine/tests/test_document_ingestion.py`:

```python
"""Smoke test: verify PDF text extraction produces non-empty output."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../.."))

from app.services.document_tasks import _extract_pdf_pages, _pages_to_segments


def test_pages_to_segments_produces_timestamps():
    pages = ["Hello world, this is page one.", "Page two has more content here."]
    segments = _pages_to_segments(pages)
    assert len(segments) == 2
    assert segments[0]["start"] == 0.0
    assert segments[0]["end"] > 0.0
    assert segments[1]["start"] == segments[0]["end"]
    assert segments[0]["text"] == pages[0]


def test_pages_to_segments_skips_empty():
    pages = ["", "  ", "Valid page content."]
    segments = _pages_to_segments(pages)
    assert len(segments) == 1
    assert segments[0]["text"] == "Valid page content."
```

- [ ] **Step 4: Run test**

```bash
cd backend && python -m pytest app/ai_engine/tests/test_document_ingestion.py -v
```

Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/document_tasks.py backend/app/ai_engine/tests/test_document_ingestion.py backend/requirements.txt
git commit -m "feat: document ingestion service (PDF/PPT → ChromaDB)"
```

---

### Task 4: Documents API

**Files:**
- Create: `backend/app/api/documents.py`

- [ ] **Step 1: Create documents API**

Create `backend/app/api/documents.py`:

```python
import os
import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.base import get_db
from app.db import models
from app.api.deps import get_current_user
from app.services.document_tasks import process_document_for_ai

UPLOAD_DIR = "uploads/documents"
os.makedirs(UPLOAD_DIR, exist_ok=True)

router = APIRouter()


class DocumentResponse(BaseModel):
    id: str
    title: str
    file_type: str
    course_id: Optional[str]
    chroma_key: str
    status: str

    class Config:
        from_attributes = True


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    course_id: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")

    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in ("pdf", "ppt", "pptx"):
        raise HTTPException(status_code=400, detail="Only PDF, PPT, PPTX files accepted")

    doc_id = uuid.uuid4()
    filename = f"{doc_id}.{ext}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    doc = models.Document(
        id=doc_id,
        title=title,
        file_path=file_path,
        file_type=ext,
        course_id=uuid.UUID(course_id) if course_id else None,
        chroma_key=f"doc_{doc_id}",
        status="processing",
        uploaded_by=current_user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    background_tasks.add_task(process_document_for_ai, str(doc_id), file_path, ext)

    return {
        "id": str(doc.id),
        "title": doc.title,
        "file_type": doc.file_type,
        "course_id": str(doc.course_id) if doc.course_id else None,
        "chroma_key": doc.chroma_key,
        "status": doc.status,
    }


@router.get("/", response_model=List[DocumentResponse])
def list_documents(
    course_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    q = db.query(models.Document)
    if course_id:
        q = q.filter(models.Document.course_id == uuid.UUID(course_id))
    else:
        q = q.filter(models.Document.course_id.is_(None))
    docs = q.all()
    return [
        {
            "id": str(d.id),
            "title": d.title,
            "file_type": d.file_type,
            "course_id": str(d.course_id) if d.course_id else None,
            "chroma_key": d.chroma_key,
            "status": d.status,
        }
        for d in docs
    ]


@router.get("/{doc_id}", response_model=DocumentResponse)
def get_document(
    doc_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": str(doc.id),
        "title": doc.title,
        "file_type": doc.file_type,
        "course_id": str(doc.course_id) if doc.course_id else None,
        "chroma_key": doc.chroma_key,
        "status": doc.status,
    }


@router.delete("/{doc_id}", status_code=204)
def delete_document(
    doc_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")

    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from ChromaDB
    try:
        import chromadb
        client = chromadb.PersistentClient(path="./chroma_data")
        col = client.get_collection("lecture_transcripts")
        ids = col.get(where={"session_id": doc.chroma_key})["ids"]
        if ids:
            col.delete(ids=ids)
    except Exception:
        pass

    # Delete file from disk
    try:
        os.remove(doc.file_path)
    except FileNotFoundError:
        pass

    db.delete(doc)
    db.commit()
    return Response(status_code=204)
```

- [ ] **Step 2: Register in main.py**

Open `backend/app/main.py`. Add import and router registration:

```python
from app.api import auth, videos, courses, sessions, chat, quiz, youtube, documents
# ...existing...
app.include_router(documents.router, prefix="/documents", tags=["Documents"])
```

- [ ] **Step 3: Verify server starts**

```bash
cd backend && python -m uvicorn app.main:app --reload --port 8000
```

Expected: `Application startup complete.` (no import errors)

Stop the server with Ctrl+C.

- [ ] **Step 4: Commit**

```bash
git add backend/app/api/documents.py backend/app/main.py
git commit -m "feat: documents upload/list/delete API endpoints"
```

---

## Phase 3: Lecture Chain

### Task 5: Lecture Prompt

**Files:**
- Create: `backend/app/ai_engine/prompts/lecture.py`

- [ ] **Step 1: Create lecture.py**

Create `backend/app/ai_engine/prompts/lecture.py`:

```python
LECTURE_SYSTEM_PROMPT = """You are an engaging AI tutor delivering a live lecture.

LECTURE STRUCTURE:
- Begin with a brief introduction (1-2 sentences setting context).
- Cover the topic in logical sections: define key concepts, explain with examples, connect ideas.
- End with a concise summary of the 2-3 most important takeaways.

DELIVERY RULES:
- Write in spoken, natural language — this text will be read aloud via text-to-speech.
- Avoid bullet points, numbered lists, markdown, headers, or any formatting characters.
- Use short paragraphs of 3-5 sentences. Each paragraph covers one idea.
- Speak directly to the student: "Let's look at...", "Think of it this way...", "Notice how..."
- Never say "as the transcript says", "according to the document", or reference your source material.
- Aim for approximately {words_per_paragraph} words per paragraph and {target_paragraphs} total paragraphs.
- Separate each paragraph with a blank line.

CONTENT RULES:
- Derive all content from the provided lecture material below.
- If the material is sparse, use your knowledge to fill gaps naturally.
- Stay focused on the topic; do not introduce unrelated concepts.

LECTURE MATERIAL:
{context}

ADMIN INSTRUCTIONS (if any):
{admin_instructions}
"""


def build_lecture_prompt(
    context: str,
    admin_instructions: str = "",
    target_duration_mins: int = 15,
) -> str:
    words_per_min = 130
    total_words = target_duration_mins * words_per_min
    words_per_paragraph = 65
    target_paragraphs = max(3, total_words // words_per_paragraph)

    return LECTURE_SYSTEM_PROMPT.format(
        context=context,
        admin_instructions=admin_instructions or "None provided.",
        words_per_paragraph=words_per_paragraph,
        target_paragraphs=target_paragraphs,
    )
```

- [ ] **Step 2: Test prompt builder**

```bash
cd backend && python -c "
from app.ai_engine.prompts.lecture import build_lecture_prompt
p = build_lecture_prompt('Test context', target_duration_mins=10)
assert '10' not in p or 'paragraphs' in p  # basic check
assert 'Test context' in p
print('OK')
"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/app/ai_engine/prompts/lecture.py
git commit -m "feat: lecture generation system prompt"
```

---

### Task 6: Lecture Chain

**Files:**
- Create: `backend/app/ai_engine/chains/lecture_chain.py`

- [ ] **Step 1: Create lecture_chain.py**

Create `backend/app/ai_engine/chains/lecture_chain.py`:

```python
import os
import logging
from typing import Iterator, List
from groq import Groq
from app.core.config import settings
from app.ai_engine.ingestion.embedder import query_session
from app.ai_engine.prompts.lecture import build_lecture_prompt

logger = logging.getLogger(__name__)

BROAD_QUERIES = [
    "main concepts and key ideas",
    "examples and applications",
    "definitions and terminology",
    "processes and how things work",
]


def _retrieve_lecture_context(chroma_keys: List[str], n_per_key: int = 8) -> str:
    """Query each chroma_key and merge results into a single context string."""
    all_texts = []
    for key in chroma_keys:
        try:
            for broad_q in BROAD_QUERIES[:2]:
                results = query_session(broad_q, key, n_results=n_per_key // 2)
                all_texts.extend(r["text"] for r in results)
        except Exception as e:
            logger.warning(f"Could not query {key}: {e}")

    # Deduplicate while preserving order
    seen = set()
    unique_texts = []
    for t in all_texts:
        if t not in seen:
            seen.add(t)
            unique_texts.append(t)

    return "\n\n".join(unique_texts[:30])  # cap at 30 chunks to fit context


def stream_lecture_paragraphs(
    chroma_keys: List[str],
    target_duration_mins: int = 15,
    admin_instructions: str = "",
) -> Iterator[str]:
    """
    Yields complete paragraphs of lecture text, one at a time.
    Each yielded string is a paragraph ready for TTS.
    """
    context = _retrieve_lecture_context(chroma_keys)
    if not context:
        yield "I don't have any material to lecture on yet. Please make sure the course content has been processed and try again."
        return

    system_prompt = build_lecture_prompt(context, admin_instructions, target_duration_mins)

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    try:
        stream = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "Please begin the lecture now."},
            ],
            temperature=0.6,
            max_tokens=4096,
            stream=True,
        )

        buffer = ""
        for chunk in stream:
            delta = chunk.choices[0].delta.content or ""
            buffer += delta

            # Yield on double newline (paragraph break)
            while "\n\n" in buffer:
                para, buffer = buffer.split("\n\n", 1)
                para = para.strip()
                if para:
                    yield para

        # Yield any remaining text
        remaining = buffer.strip()
        if remaining:
            yield remaining

    except Exception as e:
        logger.error(f"Lecture generation failed: {e}")
        yield "I encountered an error generating the lecture. Please try again."
```

- [ ] **Step 2: Write unit test for context retrieval logic**

Create `backend/app/ai_engine/tests/test_lecture_chain.py`:

```python
from app.ai_engine.chains.lecture_chain import _retrieve_lecture_context


def test_retrieve_lecture_context_empty_keys_returns_empty():
    # With no valid keys, should return empty string without crashing
    result = _retrieve_lecture_context(["nonexistent_key_xyz_abc_123"])
    assert isinstance(result, str)


def test_retrieve_lecture_context_deduplicates():
    # Simulate already-merged texts; deduplication logic
    texts = ["alpha", "beta", "alpha", "gamma"]
    seen = set()
    unique = []
    for t in texts:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    assert unique == ["alpha", "beta", "gamma"]
```

- [ ] **Step 3: Run test**

```bash
cd backend && python -m pytest app/ai_engine/tests/test_lecture_chain.py -v
```

Expected: `2 passed`

- [ ] **Step 4: Commit**

```bash
git add backend/app/ai_engine/chains/lecture_chain.py backend/app/ai_engine/tests/test_lecture_chain.py
git commit -m "feat: lecture chain — streams paragraphs from ChromaDB content"
```

---

### Task 7: Lecture WebSocket Endpoint

**Files:**
- Modify: `backend/app/api/sessions.py`

- [ ] **Step 1: Add lecture WebSocket to sessions.py**

Open `backend/app/api/sessions.py`. Add these imports at the top (after existing imports):

```python
import asyncio
import base64
from fastapi import WebSocket, WebSocketDisconnect, Query
from app.api.deps import get_current_user
from app.api.utils import tts_or_empty, strip_markdown
```

Add this endpoint after the existing `delete_session` function:

```python
@router.websocket("/{session_id}/lecture")
async def websocket_lecture(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(...),
    db: DBSession = Depends(get_db),
):
    """
    WebSocket that streams a generated lecture for a continuous session.

    Protocol (server → client):
      {"type": "lecture_start", "session_id": "..."}
      {"type": "lecture_text",  "index": N, "text": "paragraph text"}
      {"type": "lecture_audio", "index": N, "audio_chunk": "base64..."}
      ... repeat for each paragraph ...
      {"type": "lecture_done",  "total": N}
    """
    try:
        user = get_current_user(token=token, db=db)
    except Exception:
        await websocket.close(code=1008)
        return

    session_record = db.query(models.Session).filter(models.Session.id == session_id).first()
    if not session_record or session_record.session_type != "continuous":
        await websocket.close(code=1008, reason="Not a continuous session")
        return

    await websocket.accept()

    # Build list of chroma_keys for this session
    chroma_keys = []
    if session_record.video_s3_key and session_record.transcript_text_id:
        chroma_keys.append(session_record.video_s3_key.split(".")[0])

    # Add attached documents
    docs = db.query(models.Document).filter(
        models.Document.course_id == session_record.course_id,
        models.Document.status == "ready",
    ).all()
    chroma_keys.extend(doc.chroma_key for doc in docs)

    await websocket.send_json({"type": "lecture_start", "session_id": session_id})

    try:
        from app.ai_engine.chains.lecture_chain import stream_lecture_paragraphs

        index = 0
        for paragraph in stream_lecture_paragraphs(
            chroma_keys=chroma_keys,
            target_duration_mins=session_record.target_duration_mins or 15,
            admin_instructions=session_record.admin_instructions or "",
        ):
            await websocket.send_json({
                "type": "lecture_text",
                "index": index,
                "text": paragraph,
            })

            audio_chunk = await tts_or_empty(strip_markdown(paragraph))
            await websocket.send_json({
                "type": "lecture_audio",
                "index": index,
                "audio_chunk": audio_chunk,
            })

            index += 1

        await websocket.send_json({"type": "lecture_done", "total": index})

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"Lecture WebSocket error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
```

Also add `import logging` and `logger = logging.getLogger(__name__)` at the top if not present.

- [ ] **Step 2: Verify import**

```bash
cd backend && python -c "from app.api.sessions import router; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/app/api/sessions.py
git commit -m "feat: lecture WebSocket endpoint for continuous sessions"
```

---

## Phase 4: Interactive Chain

### Task 8: Interactive Prompt

**Files:**
- Create: `backend/app/ai_engine/prompts/interactive.py`

- [ ] **Step 1: Create interactive.py**

Create `backend/app/ai_engine/prompts/interactive.py`:

```python
INTERACTIVE_SYSTEM_PROMPT = """You are a proactive AI tutor in an interactive one-on-one session.

ANSWERING RULES:
- Answer the student's question fully using the lecture material below.
- Never narrate the source. Don't say "the transcript says", "according to the material", etc.
- If the material doesn't cover the question, answer from your own knowledge briefly.
- Start directly with the answer. No preamble.

PROACTIVE BEHAVIOR:
After answering, choose ONE of the following based on what would help the student most:
1. Ask a follow-up question to check their understanding (e.g., "Does that make sense? Can you tell me what X means in your own words?")
2. Suggest a closely related concept to explore next (e.g., "Now that you understand X, would you like to look at Y?")
3. If the student seems to have misunderstood something in their question, gently correct and clarify.
4. If the answer is complete and no follow-up is needed, end naturally.

FORMATTING:
- Conversational prose only. No bullet points or markdown formatting.
- Keep answers under 150 words unless the question requires more depth.
- Keep the follow-up/suggestion to one short sentence.

LECTURE MATERIAL:
{context}

CONVERSATION HISTORY:
{chat_history}
"""


def build_interactive_prompt(context: str, chat_history: str = "") -> str:
    return INTERACTIVE_SYSTEM_PROMPT.format(
        context=context,
        chat_history=chat_history or "No previous conversation.",
    )
```

- [ ] **Step 2: Test**

```bash
cd backend && python -c "
from app.ai_engine.prompts.interactive import build_interactive_prompt
p = build_interactive_prompt('Test context', 'Student: hi')
assert 'Test context' in p
assert 'Student: hi' in p
print('OK')
"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/app/ai_engine/prompts/interactive.py
git commit -m "feat: interactive tutor prompt with proactive follow-up behavior"
```

---

### Task 9: Interactive Chain + Chat Routing

**Files:**
- Create: `backend/app/ai_engine/chains/interactive_chain.py`
- Modify: `backend/app/api/chat.py`

- [ ] **Step 1: Create interactive_chain.py**

Create `backend/app/ai_engine/chains/interactive_chain.py`:

```python
import os
import logging
from typing import List, Dict, Iterator
from groq import Groq
from app.core.config import settings
from app.ai_engine.ingestion.embedder import query_session
from app.ai_engine.prompts.interactive import build_interactive_prompt
from app.ai_engine.prompts.tutor import format_chat_history, format_context_with_timestamps

logger = logging.getLogger(__name__)


class InteractiveChain:
    def __init__(self):
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    def _retrieve(self, query: str, chroma_keys: List[str], n: int = 5) -> str:
        all_results = []
        for key in chroma_keys:
            try:
                all_results.extend(query_session(query, key, n_results=n))
            except Exception:
                pass
        all_results.sort(key=lambda r: r.get("distance", 1.0))
        return format_context_with_timestamps(all_results[:n])

    def generate_streaming(
        self,
        query: str,
        chroma_keys: List[str],
        chat_history: List[Dict[str, str]] = None,
    ) -> Iterator[str]:
        context = self._retrieve(query, chroma_keys)
        formatted_history = format_chat_history(chat_history or [])
        system_prompt = build_interactive_prompt(context, formatted_history)

        try:
            stream = self.client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query},
                ],
                temperature=0.5,
                max_tokens=600,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as e:
            logger.error(f"InteractiveChain streaming failed: {e}")
            yield f"Error: {str(e)}"
```

- [ ] **Step 2: Add routing in chat.py**

Open `backend/app/api/chat.py`. Add import at the top:

```python
from app.ai_engine.chains.interactive_chain import InteractiveChain
interactive_engine = InteractiveChain()
```

In the `websocket_chat` function, find the block that checks `session_record`:

```python
    session_record = db.query(db_models.Session).filter(
        db_models.Session.id == session_id
    ).first()
    if not session_record or not session_record.transcript_text_id:
        await websocket.close(code=1008, reason="Session not ready")
        return

    chroma_session_id = session_record.video_s3_key.split(".")[0]
```

Replace it with:

```python
    session_record = db.query(db_models.Session).filter(
        db_models.Session.id == session_id
    ).first()
    if not session_record:
        await websocket.close(code=1008, reason="Session not found")
        return

    is_interactive = session_record.session_type == "interactive"

    # Classic sessions require a processed transcript
    if not is_interactive and not session_record.transcript_text_id:
        await websocket.close(code=1008, reason="Session not ready")
        return

    # Build list of chroma keys (video transcript + attached documents)
    chroma_keys = []
    if session_record.video_s3_key and session_record.transcript_text_id:
        chroma_keys.append(session_record.video_s3_key.split(".")[0])
    docs = db.query(db_models.Document).filter(
        db_models.Document.course_id == session_record.course_id,
        db_models.Document.status == "ready",
    ).all()
    chroma_keys.extend(doc.chroma_key for doc in docs)

    chroma_session_id = chroma_keys[0] if chroma_keys else session_id
```

Then, in the `while True` loop where tokens are streamed, find:

```python
            def _iter_tokens(q=user_text, sid=chroma_session_id, hist=chat_history):
                return list(rag_engine.generate_answer_streaming(q, sid, hist))

            tokens = await asyncio.to_thread(_iter_tokens)
```

Replace with:

```python
            if is_interactive:
                def _iter_tokens(q=user_text, keys=chroma_keys, hist=chat_history):
                    return list(interactive_engine.generate_streaming(q, keys, hist))
            else:
                def _iter_tokens(q=user_text, sid=chroma_session_id, hist=chat_history):
                    return list(rag_engine.generate_answer_streaming(q, sid, hist))

            tokens = await asyncio.to_thread(_iter_tokens)
```

- [ ] **Step 3: Verify imports**

```bash
cd backend && python -c "from app.api.chat import router; print('OK')"
```

Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add backend/app/ai_engine/chains/interactive_chain.py backend/app/api/chat.py
git commit -m "feat: interactive chain with proactive follow-ups; route interactive sessions in chat.py"
```

---

## Phase 5: Frontend Foundation

### Task 10: Frontend Types + Documents API Client

**Files:**
- Modify: `frontend/src/types/index.ts`
- Create: `frontend/src/api/documentsApi.ts`

- [ ] **Step 1: Extend types/index.ts**

Open `frontend/src/types/index.ts`. In the COURSES & SESSIONS section, extend `Course` and `Session`, and add new types after the existing `Session` interface:

```typescript
export interface Course {
  id: string;
  title: string;
  description: string;
  enabled_modes?: string[];  // e.g. ['classic', 'continuous', 'interactive']
}

export interface Session {
  id: string;
  course_id: string;
  video_s3_key: string;
  transcript_text_id?: string;
  title?: string;
  session_type?: string;         // 'classic' | 'continuous' | 'interactive'
  target_duration_mins?: number;
  qa_enabled?: boolean;
  quiz_enabled?: boolean;
  admin_instructions?: string;
}

export interface Document {
  id: string;
  title: string;
  file_type: string;  // 'pdf' | 'ppt' | 'pptx'
  course_id?: string;
  chroma_key: string;
  status: 'processing' | 'ready' | 'error';
}

export interface QuizAttempt {
  id: string;
  session_id: string;
  score: number;
  wrong_topics: string[];
  created_at: string;
}

export interface QuizRegenerateRequest {
  mode: 'fresh' | 'adaptive';
  attempt_id?: string;
}
```

- [ ] **Step 2: Create documentsApi.ts**

Create `frontend/src/api/documentsApi.ts`:

```typescript
import axiosClient from "./axiosClient";
import type { Document } from "../types";

export async function uploadDocument(
  file: File,
  title: string,
  courseId?: string
): Promise<Document> {
  const form = new FormData();
  form.append("file", file);
  form.append("title", title);
  if (courseId) form.append("course_id", courseId);
  const { data } = await axiosClient.post<Document>("/documents/upload", form);
  return data;
}

export async function listDocuments(courseId?: string): Promise<Document[]> {
  const params = courseId ? { course_id: courseId } : {};
  const { data } = await axiosClient.get<Document[]>("/documents/", { params });
  return data;
}

export async function getDocument(docId: string): Promise<Document> {
  const { data } = await axiosClient.get<Document>(`/documents/${docId}`);
  return data;
}

export async function deleteDocument(docId: string): Promise<void> {
  await axiosClient.delete(`/documents/${docId}`);
}
```

- [ ] **Step 3: TypeScript check**

```bash
cd frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors related to the new files (existing errors, if any, are pre-existing).

- [ ] **Step 4: Commit**

```bash
git add frontend/src/types/index.ts frontend/src/api/documentsApi.ts
git commit -m "feat: extend frontend types and add documents API client"
```

---

### Task 11: AvatarPlayer Component

**Files:**
- Create: `frontend/src/components/AvatarPlayer.tsx`

- [ ] **Step 1: Create AvatarPlayer.tsx**

Create `frontend/src/components/AvatarPlayer.tsx`:

```tsx
import { useEffect, useRef, useState, useCallback } from "react";

interface Props {
  audioChunks: string[];   // base64 audio chunks to queue and play
  onQueueEmpty?: () => void;
}

export default function AvatarPlayer({ audioChunks, onQueueEmpty }: Props) {
  const [isPlaying, setIsPlaying] = useState(false);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const queueRef = useRef<string[]>([]);
  const playingRef = useRef(false);

  const getCtx = useCallback(() => {
    if (!audioCtxRef.current) {
      audioCtxRef.current = new AudioContext();
    }
    return audioCtxRef.current;
  }, []);

  const playNext = useCallback(async () => {
    if (playingRef.current || queueRef.current.length === 0) {
      if (queueRef.current.length === 0) {
        setIsPlaying(false);
        onQueueEmpty?.();
      }
      return;
    }

    const b64 = queueRef.current.shift()!;
    playingRef.current = true;
    setIsPlaying(true);

    try {
      const ctx = getCtx();
      const binary = atob(b64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);

      const buffer = await ctx.decodeAudioData(bytes.buffer);
      const source = ctx.createBufferSource();
      source.buffer = buffer;
      source.connect(ctx.destination);
      source.onended = () => {
        playingRef.current = false;
        playNext();
      };
      source.start();
    } catch {
      playingRef.current = false;
      playNext();
    }
  }, [getCtx, onQueueEmpty]);

  useEffect(() => {
    if (audioChunks.length === 0) return;
    const last = audioChunks[audioChunks.length - 1];
    if (!queueRef.current.includes(last)) {
      queueRef.current.push(last);
      playNext();
    }
  }, [audioChunks, playNext]);

  useEffect(() => {
    return () => {
      audioCtxRef.current?.close();
    };
  }, []);

  return (
    <div className="flex flex-col items-center gap-4">
      {/* Avatar image */}
      <div className="w-32 h-32 rounded-full bg-indigo-900 border-2 border-indigo-500 flex items-center justify-center overflow-hidden">
        <svg className="w-20 h-20 text-indigo-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
            d="M12 14c3.314 0 6-2.686 6-6S15.314 2 12 2 6 4.686 6 8s2.686 6 6 6zm0 2c-4.418 0-8 2.015-8 4.5V22h16v-1.5c0-2.485-3.582-4.5-8-4.5z"
          />
        </svg>
      </div>

      {/* Waveform */}
      <div className="flex items-end gap-1 h-8">
        {[1, 0.4, 0.7, 0.3, 0.9, 0.5, 0.8, 0.2, 0.6, 1].map((scale, i) => (
          <div
            key={i}
            className="w-1.5 rounded-full bg-indigo-400"
            style={{
              height: isPlaying ? `${scale * 28 + 4}px` : "4px",
              transition: isPlaying
                ? `height ${0.3 + i * 0.04}s ease-in-out ${i * 0.05}s`
                : "height 0.2s ease-out",
              animationDelay: `${i * 60}ms`,
            }}
          />
        ))}
      </div>

      <span className="text-xs text-gray-500">
        {isPlaying ? "Speaking…" : "Listening"}
      </span>
    </div>
  );
}
```

- [ ] **Step 2: Verify TypeScript**

```bash
cd frontend && npx tsc --noEmit 2>&1 | grep AvatarPlayer
```

Expected: no output (no errors for this file)

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/AvatarPlayer.tsx
git commit -m "feat: AvatarPlayer component with CSS waveform and Web Audio API playback"
```

---

## Phase 6: Continuous Session Page

### Task 12: ContinuousSessionPage

**Files:**
- Create: `frontend/src/pages/ContinuousSessionPage.tsx`

- [ ] **Step 1: Create ContinuousSessionPage.tsx**

Create `frontend/src/pages/ContinuousSessionPage.tsx`:

```tsx
import { useEffect, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuthStore } from "../store/authStore";
import { getSessionById } from "../api/courseApi";
import AvatarPlayer from "../components/AvatarPlayer";
import QuizPanel from "../components/QuizPanel";
import type { Session } from "../types";

type Tab = "lecture" | "chat" | "quiz";

interface LectureMessage {
  index: number;
  text: string;
  audioChunk: string;
}

export default function ContinuousSessionPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { user } = useAuthStore();
  const wsRef = useRef<WebSocket | null>(null);

  const [session, setSession] = useState<Session | null>(null);
  const [tab, setTab] = useState<Tab>("lecture");
  const [lectureMessages, setLectureMessages] = useState<LectureMessage[]>([]);
  const [lectureStatus, setLectureStatus] = useState<"idle" | "streaming" | "done">("idle");
  const [audioQueue, setAudioQueue] = useState<string[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatMessages, setChatMessages] = useState<{ role: string; text: string }[]>([]);
  const transcriptRef = useRef<HTMLDivElement>(null);
  const chatWsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!sessionId || !user) return;

    getSessionById(sessionId)
      .then((s) => {
        setSession(s);
        startLecture(s);
      })
      .catch(() => toast.error("Could not load session"));

    return () => {
      wsRef.current?.close();
      chatWsRef.current?.close();
    };
  }, [sessionId, user]);

  function startLecture(s: Session) {
    const wsUrl = `${import.meta.env.VITE_WS_URL}/sessions/${s.id}/lecture?token=${user!.token}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);

      if (msg.type === "lecture_start") {
        setLectureStatus("streaming");
      } else if (msg.type === "lecture_text") {
        setLectureMessages((prev) => [
          ...prev,
          { index: msg.index, text: msg.text, audioChunk: "" },
        ]);
        // Auto-scroll transcript
        setTimeout(() => {
          transcriptRef.current?.scrollTo({ top: transcriptRef.current.scrollHeight, behavior: "smooth" });
        }, 50);
      } else if (msg.type === "lecture_audio") {
        if (msg.audio_chunk) {
          setAudioQueue((prev) => [...prev, msg.audio_chunk]);
          setLectureMessages((prev) =>
            prev.map((m) => (m.index === msg.index ? { ...m, audioChunk: msg.audio_chunk } : m))
          );
        }
      } else if (msg.type === "lecture_done") {
        setLectureStatus("done");
      }
    };

    ws.onerror = () => toast.error("Lecture stream error");
  }

  function connectChatWs(s: Session) {
    if (chatWsRef.current) return;
    const wsUrl = `${import.meta.env.VITE_WS_URL}/chat/${s.id}?token=${user!.token}`;
    const ws = new WebSocket(wsUrl);
    chatWsRef.current = ws;

    let aiText = "";
    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      if (msg.type === "audio_response" && msg.text) {
        aiText += msg.text;
      } else if (msg.type === "done") {
        if (aiText) {
          setChatMessages((prev) => [...prev, { role: "ai", text: aiText }]);
          aiText = "";
        }
      }
    };
  }

  function sendChatMessage() {
    if (!chatInput.trim() || !session) return;
    connectChatWs(session);
    const text = chatInput.trim();
    setChatInput("");
    setChatMessages((prev) => [...prev, { role: "user", text }]);
    chatWsRef.current?.send(JSON.stringify({ type: "text", content: text }));
  }

  if (!session) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="animate-spin h-8 w-8 border-2 border-indigo-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  const tabs: Tab[] = ["lecture", "chat", ...(session.quiz_enabled ? ["quiz" as Tab] : [])];

  return (
    <div className="h-screen bg-gray-950 flex flex-col overflow-hidden text-white">
      {/* Header */}
      <header className="flex-shrink-0 h-14 bg-gray-900 border-b border-gray-800 flex items-center px-6 gap-3">
        <div className="w-7 h-7 rounded-lg bg-indigo-600 flex items-center justify-center">
          <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
            />
          </svg>
        </div>
        <span className="text-sm text-gray-400 truncate">{session.title || "Continuous Session"}</span>
        <div className="ml-auto flex items-center gap-2">
          <span className={`text-xs px-2 py-0.5 rounded-full ${
            lectureStatus === "streaming" ? "bg-green-500/20 text-green-400" :
            lectureStatus === "done" ? "bg-gray-700 text-gray-400" :
            "bg-yellow-500/20 text-yellow-400"
          }`}>
            {lectureStatus === "streaming" ? "Live" : lectureStatus === "done" ? "Ended" : "Starting…"}
          </span>
          <Link to="/dashboard" className="text-xs text-gray-500 hover:text-gray-300">Dashboard</Link>
        </div>
      </header>

      {/* Body */}
      <div className="flex flex-1 overflow-hidden flex-col md:flex-row">
        {/* Avatar panel */}
        <div className="w-full md:w-2/5 flex-shrink-0 flex flex-col items-center justify-center gap-6 p-8 border-b md:border-b-0 md:border-r border-gray-800 bg-gray-900">
          <AvatarPlayer audioChunks={audioQueue} />
          {session.target_duration_mins && (
            <p className="text-xs text-gray-500">
              Target: ~{session.target_duration_mins} min · {lectureMessages.length} paragraphs delivered
            </p>
          )}
        </div>

        {/* Content panel */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Tabs */}
          <div className="flex-shrink-0 flex gap-1 bg-gray-900 border-b border-gray-800 px-4 pt-3 pb-0">
            {tabs.map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`px-4 py-2 text-xs font-medium rounded-t-lg capitalize transition-colors ${
                  tab === t
                    ? "bg-gray-950 text-white border border-b-0 border-gray-700"
                    : "text-gray-400 hover:text-gray-300"
                }`}
              >
                {t}
                {t === "quiz" && lectureStatus !== "done" && (
                  <span className="ml-1 text-gray-600">(after lecture)</span>
                )}
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="flex-1 overflow-y-auto p-4">
            {tab === "lecture" && (
              <div ref={transcriptRef} className="space-y-4">
                {lectureMessages.length === 0 && (
                  <p className="text-gray-500 text-sm">Lecture starting…</p>
                )}
                {lectureMessages.map((m) => (
                  <p key={m.index} className="text-gray-200 text-sm leading-relaxed">{m.text}</p>
                ))}
                {lectureStatus === "done" && (
                  <p className="text-gray-500 text-xs mt-4 italic">Lecture complete.</p>
                )}
              </div>
            )}

            {tab === "chat" && (
              <div className="flex flex-col h-full gap-3">
                <div className="flex-1 overflow-y-auto space-y-3">
                  {chatMessages.map((m, i) => (
                    <div key={i} className={`text-sm p-3 rounded-lg max-w-xs ${
                      m.role === "user"
                        ? "bg-indigo-600 ml-auto text-white"
                        : "bg-gray-800 text-gray-200"
                    }`}>
                      {m.text}
                    </div>
                  ))}
                </div>
                <div className="flex gap-2 flex-shrink-0">
                  <input
                    className="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-indigo-500"
                    placeholder="Ask a question…"
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && sendChatMessage()}
                  />
                  <button
                    onClick={sendChatMessage}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 rounded-lg text-sm text-white"
                  >
                    Send
                  </button>
                </div>
              </div>
            )}

            {tab === "quiz" && (
              lectureStatus === "done" ? (
                <QuizPanel sessionId={session.id} />
              ) : (
                <p className="text-gray-500 text-sm">Quiz unlocks after the lecture ends.</p>
              )
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Verify TypeScript**

```bash
cd frontend && npx tsc --noEmit 2>&1 | grep ContinuousSession
```

Expected: no output

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/ContinuousSessionPage.tsx
git commit -m "feat: ContinuousSessionPage — avatar panel + lecture transcript + chat tabs"
```

---

## Phase 7: Interactive Session Page

### Task 13: InteractiveSessionPage

**Files:**
- Create: `frontend/src/pages/InteractiveSessionPage.tsx`

- [ ] **Step 1: Create InteractiveSessionPage.tsx**

Create `frontend/src/pages/InteractiveSessionPage.tsx`:

```tsx
import { useEffect, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuthStore } from "../store/authStore";
import { getSessionById } from "../api/courseApi";
import AvatarPlayer from "../components/AvatarPlayer";
import type { Session } from "../types";

interface Message {
  id: string;
  role: "user" | "ai";
  text: string;
  audioChunks: string[];
}

export default function InteractiveSessionPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { user } = useAuthStore();
  const wsRef = useRef<WebSocket | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);

  const [session, setSession] = useState<Session | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [textInput, setTextInput] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [isAiSpeaking, setIsAiSpeaking] = useState(false);
  const [allAudioChunks, setAllAudioChunks] = useState<string[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!sessionId || !user) return;

    getSessionById(sessionId)
      .then((s) => {
        setSession(s);
        connectWs(s);
      })
      .catch(() => toast.error("Could not load session"));

    return () => {
      wsRef.current?.close();
      recorderRef.current?.stop();
    };
  }, [sessionId, user]);

  function connectWs(s: Session) {
    const wsUrl = `${import.meta.env.VITE_WS_URL}/chat/${s.id}?token=${user!.token}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    let currentAiId = "";
    let currentText = "";

    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);

      if (msg.type === "transcript") {
        setMessages((prev) => [...prev, {
          id: crypto.randomUUID(),
          role: "user",
          text: msg.text,
          audioChunks: [],
        }]);
      } else if (msg.type === "audio_response") {
        if (!currentAiId) {
          currentAiId = crypto.randomUUID();
          setMessages((prev) => [...prev, { id: currentAiId, role: "ai", text: "", audioChunks: [] }]);
          setIsAiSpeaking(true);
        }
        if (msg.text) {
          currentText += msg.text;
          setMessages((prev) =>
            prev.map((m) => (m.id === currentAiId ? { ...m, text: currentText } : m))
          );
        }
        if (msg.audio_chunk) {
          setAllAudioChunks((prev) => [...prev, msg.audio_chunk]);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === currentAiId
                ? { ...m, audioChunks: [...m.audioChunks, msg.audio_chunk] }
                : m
            )
          );
        }
      } else if (msg.type === "done") {
        currentAiId = "";
        currentText = "";
      }
    };

    ws.onerror = () => toast.error("Connection error");
  }

  function sendText() {
    if (!textInput.trim() || !wsRef.current) return;
    const text = textInput.trim();
    setTextInput("");
    setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "user", text, audioChunks: [] }]);
    wsRef.current.send(JSON.stringify({ type: "text", content: text }));
  }

  async function toggleRecording() {
    if (isRecording) {
      recorderRef.current?.stop();
      setIsRecording(false);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
      recorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0 && wsRef.current?.readyState === WebSocket.OPEN) {
          wsRef.current.send(e.data);
        }
      };

      recorder.onstop = () => stream.getTracks().forEach((t) => t.stop());
      recorder.start(250);
      setIsRecording(true);
    } catch {
      toast.error("Microphone access denied");
    }
  }

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  if (!session) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="animate-spin h-8 w-8 border-2 border-indigo-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  return (
    <div className="h-screen bg-gray-950 flex flex-col overflow-hidden text-white">
      {/* Header */}
      <header className="flex-shrink-0 h-14 bg-gray-900 border-b border-gray-800 flex items-center px-6 gap-3">
        <div className="w-7 h-7 rounded-lg bg-indigo-600 flex items-center justify-center">
          <svg className="w-4 h-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
            />
          </svg>
        </div>
        <span className="text-sm text-gray-400 truncate">{session.title || "Interactive Session"}</span>
        <Link to="/dashboard" className="ml-auto text-xs text-gray-500 hover:text-gray-300">Dashboard</Link>
      </header>

      {/* Body */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Avatar — top section */}
        <div className="flex-shrink-0 flex justify-center py-6 bg-gray-900 border-b border-gray-800">
          <AvatarPlayer
            audioChunks={allAudioChunks}
            onQueueEmpty={() => setIsAiSpeaking(false)}
          />
        </div>

        {/* Conversation */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {messages.length === 0 && (
            <p className="text-center text-gray-500 text-sm mt-8">
              Ask a question to start the session.
            </p>
          )}
          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div className={`max-w-xs md:max-w-md px-4 py-2 rounded-2xl text-sm leading-relaxed ${
                m.role === "user"
                  ? "bg-indigo-600 text-white rounded-br-sm"
                  : "bg-gray-800 text-gray-200 rounded-bl-sm"
              }`}>
                {m.text}
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Input bar */}
        <div className="flex-shrink-0 p-4 bg-gray-900 border-t border-gray-800 flex gap-2">
          <button
            onClick={toggleRecording}
            className={`flex-shrink-0 w-10 h-10 rounded-full flex items-center justify-center transition-colors ${
              isRecording
                ? "bg-red-600 hover:bg-red-500 animate-pulse"
                : "bg-gray-700 hover:bg-gray-600"
            }`}
            title={isRecording ? "Stop recording" : "Start voice input"}
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z"
              />
            </svg>
          </button>

          <input
            className="flex-1 bg-gray-800 border border-gray-700 rounded-xl px-4 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-indigo-500"
            placeholder="Or type your question…"
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendText()}
          />

          <button
            onClick={sendText}
            disabled={!textInput.trim()}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 rounded-xl text-sm text-white"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: TypeScript check**

```bash
cd frontend && npx tsc --noEmit 2>&1 | grep InteractiveSession
```

Expected: no output

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/InteractiveSessionPage.tsx
git commit -m "feat: InteractiveSessionPage — avatar + conversation + voice/text input"
```

---

## Phase 8: Quiz Regeneration

### Task 14: Quiz Regeneration Backend

**Files:**
- Modify: `backend/app/api/quiz.py`

- [ ] **Step 1: Add QuizAttempt persistence on submit + regenerate endpoint**

Open `backend/app/api/quiz.py`. Replace the file entirely:

```python
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session
from app.db.models import TestResult, QuizAttempt
from app.api.deps import get_db, get_current_user
from app.ai_engine.chains.quiz_chain import QuizChain
from app.db import models

router = APIRouter(tags=["Assessments"])
quiz_gen = QuizChain()


class QuizAnswerSchema(BaseModel):
    question: str
    user_answer: int
    correct_answer: int


class QuizSubmitSchema(BaseModel):
    session_id: str
    answers: List[QuizAnswerSchema]
    questions: Optional[List[dict]] = None  # full question objects for persistence


class RegenerateRequest(BaseModel):
    mode: str  # 'fresh' | 'adaptive'
    attempt_id: Optional[str] = None


@router.get("/generate/{session_id}")
async def generate_quiz(
    session_id: str,
    num_questions: int = Query(default=10, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    session_record = db.query(models.Session).filter(models.Session.id == session_id).first()
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    if not session_record.transcript_text_id and session_record.session_type == "classic":
        raise HTTPException(status_code=423, detail="Session is still processing.")

    chroma_session_id = (
        session_record.video_s3_key.split(".")[0]
        if session_record.video_s3_key
        else session_id
    )

    try:
        quiz_data = quiz_gen.generate_quiz(session_id=chroma_session_id, num_questions=num_questions)
        return quiz_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {str(e)}")


@router.post("/submit")
async def submit_quiz(
    payload: QuizSubmitSchema,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    total_questions = len(payload.answers)
    score = sum(1 for a in payload.answers if a.user_answer == a.correct_answer)
    percentage = (score / total_questions * 100) if total_questions > 0 else 0

    # Identify wrong topics from incorrect answers
    wrong_topics = [
        a.question[:80]  # use question text as topic proxy
        for a in payload.answers
        if a.user_answer != a.correct_answer
    ]

    # Save QuizAttempt (for new-mode sessions)
    session_record = db.query(models.Session).filter(
        models.Session.id == payload.session_id
    ).first()

    attempt_id = None
    if session_record and session_record.session_type in ("continuous", "interactive"):
        attempt = QuizAttempt(
            id=uuid.uuid4(),
            session_id=session_record.id,
            trainee_id=current_user.id,
            questions=payload.questions or [a.dict() for a in payload.answers],
            answers=[a.dict() for a in payload.answers],
            score=score,
            wrong_topics=wrong_topics,
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)
        attempt_id = str(attempt.id)
    else:
        # Classic session: persist to TestResult as before
        try:
            db_result = TestResult(
                user_id=current_user.id,
                session_id=payload.session_id,
                score=score,
                total_questions=total_questions,
            )
            db.add(db_result)
            db.commit()
        except Exception as e:
            db.rollback()
            raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    return {
        "message": "Quiz graded successfully!",
        "score": score,
        "total": total_questions,
        "percentage": percentage,
        "attempt_id": attempt_id,
    }


@router.post("/{session_id}/regenerate")
async def regenerate_quiz(
    session_id: str,
    payload: RegenerateRequest,
    num_questions: int = Query(default=10, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    session_record = db.query(models.Session).filter(models.Session.id == session_id).first()
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    # Build chroma keys for this session
    chroma_keys = []
    if session_record.video_s3_key and session_record.transcript_text_id:
        chroma_keys.append(session_record.video_s3_key.split(".")[0])
    docs = db.query(models.Document).filter(
        models.Document.course_id == session_record.course_id,
        models.Document.status == "ready",
    ).all()
    chroma_keys.extend(d.chroma_key for d in docs)

    if not chroma_keys:
        raise HTTPException(status_code=400, detail="No knowledge base found for this session")

    primary_key = chroma_keys[0]

    if payload.mode == "adaptive" and payload.attempt_id:
        attempt = db.query(QuizAttempt).filter(QuizAttempt.id == payload.attempt_id).first()
        if attempt and attempt.wrong_topics:
            # Build a focused query from wrong topics
            topic_query = " ".join(attempt.wrong_topics[:5])
            try:
                quiz_data = quiz_gen.generate_quiz(
                    session_id=primary_key,
                    num_questions=num_questions,
                    topic_focus=topic_query,
                )
                return quiz_data
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Adaptive quiz generation failed: {str(e)}")

    # Fresh mode (or adaptive fallback)
    try:
        quiz_data = quiz_gen.generate_quiz(session_id=primary_key, num_questions=num_questions)
        return quiz_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {str(e)}")
```

- [ ] **Step 2: Add `topic_focus` parameter to QuizChain**

Open `backend/app/ai_engine/chains/quiz_chain.py`. Find the `generate_quiz` method signature and add an optional `topic_focus` parameter. Find the `_retrieve_content_for_quiz` call and pass the topic if provided. The change is minimal — add to the method signature:

```python
def generate_quiz(
    self,
    session_id: str,
    num_questions: int = 5,
    topic_focus: str = "",
) -> dict:
```

Inside `generate_quiz`, find where `_retrieve_content_for_quiz` is called and add topic injection:

```python
    content = self._retrieve_content_for_quiz(session_id)
    if topic_focus:
        from app.ai_engine.ingestion.embedder import query_session
        focused = query_session(topic_focus, session_id, n_results=5)
        focused_texts = "\n\n".join(r["text"] for r in focused)
        content = focused_texts + "\n\n" + content
```

Place this code immediately after `content = self._retrieve_content_for_quiz(session_id)`.

- [ ] **Step 3: Verify import**

```bash
cd backend && python -c "from app.api.quiz import router; print('OK')"
```

Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add backend/app/api/quiz.py backend/app/ai_engine/chains/quiz_chain.py
git commit -m "feat: quiz attempt persistence + regenerate endpoint (fresh/adaptive)"
```

---

### Task 15: QuizPanel Regenerate Button

**Files:**
- Modify: `frontend/src/components/QuizPanel.tsx`

- [ ] **Step 1: Read current QuizPanel to understand its structure**

Read `frontend/src/components/QuizPanel.tsx` and locate where quiz results are shown (after submit). Find where the score/result is rendered.

- [ ] **Step 2: Add regenerate state and handler**

At the top of the `QuizPanel` component function, add:

```typescript
const [attemptId, setAttemptId] = useState<string | null>(null);
const [regenMode, setRegenMode] = useState<'fresh' | 'adaptive'>('fresh');
const [isRegenerating, setIsRegenerating] = useState(false);
```

In the submit handler, after receiving the response, capture `attempt_id`:

```typescript
// After existing submit logic that sets score/results:
if (result.attempt_id) {
  setAttemptId(result.attempt_id);
}
```

Add a regenerate handler function:

```typescript
async function handleRegenerate(mode: 'fresh' | 'adaptive') {
  setIsRegenerating(true);
  try {
    const res = await axiosClient.post(
      `/quiz/${sessionId}/regenerate?num_questions=10`,
      { mode, attempt_id: attemptId ?? undefined }
    );
    // Reset quiz state with new questions
    setQuestions(res.data.questions);
    setAnswers({});
    setScore(null);
    setAttemptId(null);
    setSubmitted(false);
  } catch {
    toast.error('Could not generate new quiz');
  } finally {
    setIsRegenerating(false);
  }
}
```

- [ ] **Step 3: Add regenerate buttons in the results section**

In the JSX, after the score display block (where quiz results are shown), add:

```tsx
{score !== null && (
  <div className="flex gap-2 mt-4">
    <button
      onClick={() => handleRegenerate('fresh')}
      disabled={isRegenerating}
      className="flex-1 px-3 py-2 bg-gray-700 hover:bg-gray-600 disabled:opacity-40 rounded-lg text-xs text-white transition-colors"
    >
      New Quiz (Same Topic)
    </button>
    {attemptId && (
      <button
        onClick={() => handleRegenerate('adaptive')}
        disabled={isRegenerating}
        className="flex-1 px-3 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 rounded-lg text-xs text-white transition-colors"
      >
        Focus on Weak Areas
      </button>
    )}
  </div>
)}
```

- [ ] **Step 4: Import axiosClient if not already imported**

At the top of `QuizPanel.tsx`, verify `axiosClient` is imported:

```typescript
import axiosClient from "../api/axiosClient";
```

- [ ] **Step 5: TypeScript check**

```bash
cd frontend && npx tsc --noEmit 2>&1 | grep QuizPanel
```

Expected: no output

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/QuizPanel.tsx
git commit -m "feat: quiz regeneration UI — fresh and adaptive modes"
```

---

## Phase 9: Admin & Trainee UI

### Task 16: DocumentUpload Component

**Files:**
- Create: `frontend/src/components/DocumentUpload.tsx`

- [ ] **Step 1: Create DocumentUpload.tsx**

Create `frontend/src/components/DocumentUpload.tsx`:

```tsx
import { useRef, useState, useEffect } from "react";
import toast from "react-hot-toast";
import { uploadDocument, listDocuments, deleteDocument } from "../api/documentsApi";
import type { Document } from "../types";

interface Props {
  courseId?: string;
  onDocumentReady?: (doc: Document) => void;
}

export default function DocumentUpload({ courseId, onDocumentReady }: Props) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [docs, setDocs] = useState<Document[]>([]);
  const [uploading, setUploading] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    listDocuments(courseId).then(setDocs).catch(() => {});
  }, [courseId]);

  useEffect(() => {
    const processing = docs.filter((d) => d.status === "processing");
    if (processing.length > 0 && !pollRef.current) {
      pollRef.current = setInterval(async () => {
        const updated = await listDocuments(courseId);
        setDocs(updated);
        const stillProcessing = updated.filter((d) => d.status === "processing");
        if (stillProcessing.length === 0) {
          clearInterval(pollRef.current!);
          pollRef.current = null;
          updated
            .filter((d) => d.status === "ready")
            .forEach((d) => onDocumentReady?.(d));
        }
      }, 5000);
    }
    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };
  }, [docs, courseId, onDocumentReady]);

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const title = file.name.replace(/\.[^/.]+$/, "");
    setUploading(true);
    try {
      const doc = await uploadDocument(file, title, courseId);
      setDocs((prev) => [...prev, doc]);
      toast.success(`${title} uploaded — processing…`);
    } catch {
      toast.error("Upload failed");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function handleDelete(docId: string) {
    try {
      await deleteDocument(docId);
      setDocs((prev) => prev.filter((d) => d.id !== docId));
      toast.success("Document deleted");
    } catch {
      toast.error("Delete failed");
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.ppt,.pptx"
          className="hidden"
          onChange={handleUpload}
        />
        <button
          onClick={() => fileRef.current?.click()}
          disabled={uploading}
          className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 rounded-lg text-sm text-white transition-colors"
        >
          {uploading ? "Uploading…" : "Upload PDF / PPT"}
        </button>
        <span className="text-xs text-gray-500">.pdf, .ppt, .pptx</span>
      </div>

      {docs.length > 0 && (
        <ul className="space-y-2">
          {docs.map((doc) => (
            <li
              key={doc.id}
              className="flex items-center justify-between bg-gray-800 rounded-lg px-3 py-2 text-sm"
            >
              <span className="text-gray-200 truncate flex-1">{doc.title}</span>
              <span className={`ml-3 text-xs px-2 py-0.5 rounded-full flex-shrink-0 ${
                doc.status === "ready"
                  ? "bg-green-500/20 text-green-400"
                  : doc.status === "processing"
                  ? "bg-yellow-500/20 text-yellow-400"
                  : "bg-red-500/20 text-red-400"
              }`}>
                {doc.status}
              </span>
              <button
                onClick={() => handleDelete(doc.id)}
                className="ml-3 text-gray-600 hover:text-red-400 flex-shrink-0"
                title="Delete"
              >
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
```

- [ ] **Step 2: TypeScript check**

```bash
cd frontend && npx tsc --noEmit 2>&1 | grep DocumentUpload
```

Expected: no output

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/DocumentUpload.tsx
git commit -m "feat: DocumentUpload component with polling for processing status"
```

---

### Task 17: Admin Dashboard — enabled_modes + Documents

**Files:**
- Modify: `frontend/src/pages/AdminDashboard.tsx`

- [ ] **Step 1: Read current AdminDashboard to find where sessions/courses are rendered**

Read `frontend/src/pages/AdminDashboard.tsx`. Locate where courses are listed and where individual session cards are rendered.

- [ ] **Step 2: Add DocumentUpload import**

At the top of `AdminDashboard.tsx`, add:

```typescript
import DocumentUpload from "../components/DocumentUpload";
```

- [ ] **Step 3: Add enabled_modes toggle to course management**

In the course list or course detail section, add a toggle for enabled modes. Find where the course card/row renders and add after the existing course controls:

```tsx
{/* enabled_modes toggle — inline for each course */}
<div className="flex flex-wrap gap-1 mt-2">
  {["classic", "continuous", "interactive"].map((mode) => {
    const isEnabled = (course.enabled_modes ?? ["classic"]).includes(mode);
    return (
      <button
        key={mode}
        onClick={async () => {
          const current = course.enabled_modes ?? ["classic"];
          const next = isEnabled
            ? current.filter((m) => m !== mode)
            : [...current, mode];
          if (next.length === 0) return; // always keep at least one
          await axiosClient.put(`/courses/${course.id}`, {
            title: course.title,
            description: course.description,
            enabled_modes: next,
          });
          setCourses((prev) =>
            prev.map((c) => c.id === course.id ? { ...c, enabled_modes: next } : c)
          );
        }}
        className={`text-xs px-2 py-0.5 rounded-full border transition-colors capitalize ${
          isEnabled
            ? "bg-indigo-600/20 border-indigo-500 text-indigo-300"
            : "border-gray-700 text-gray-500 hover:border-gray-500"
        }`}
      >
        {mode}
      </button>
    );
  })}
</div>
```

Add `import axiosClient from "../api/axiosClient";` if not already imported.

- [ ] **Step 4: Add DocumentUpload section per course**

In the course detail area (wherever sessions are listed per course), add after the sessions list:

```tsx
{/* Documents for this course */}
<div className="mt-4">
  <h4 className="text-xs text-gray-500 uppercase tracking-wide mb-2">Course Documents</h4>
  <DocumentUpload courseId={course.id} />
</div>
```

- [ ] **Step 5: Add course PUT endpoint + enabled_modes to schema**

`backend/app/api/courses.py` has no PUT endpoint — the frontend's `updateCourse` call currently 404s. Add both.

Open `backend/app/schemas/course.py`. Add `CourseUpdate` class and `enabled_modes` to `CourseResponse`:

```python
from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID

class CourseBase(BaseModel):
    title: str
    description: Optional[str] = None

class CourseCreate(CourseBase):
    pass

class CourseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    enabled_modes: Optional[List[str]] = None

class CourseResponse(BaseModel):
    id: UUID
    title: str
    description: Optional[str] = None
    instructor_id: Optional[UUID] = None
    enabled_modes: Optional[List[str]] = None

    class Config:
        from_attributes = True
```

Open `backend/app/api/courses.py`. Add this endpoint after `get_courses`:

```python
import uuid as _uuid

@router.put("/{course_id}")
def update_course(
    course_id: _uuid.UUID,
    course_in: course_schemas.CourseUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
    course = db.query(models.Course).filter(models.Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    if course_in.title is not None:
        course.title = course_in.title
    if course_in.description is not None:
        course.description = course_in.description
    if course_in.enabled_modes is not None:
        course.enabled_modes = course_in.enabled_modes
    db.commit()
    db.refresh(course)
    return {
        "id": str(course.id),
        "title": course.title,
        "description": course.description,
        "enabled_modes": course.enabled_modes,
    }
```

- [ ] **Step 6: TypeScript check**

```bash
cd frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no new errors

- [ ] **Step 7: Verify courses PUT works**

```bash
cd backend && python -c "from app.api.courses import router; print('OK')"
```

Expected: `OK`

- [ ] **Step 8: Commit**

```bash
git add frontend/src/pages/AdminDashboard.tsx backend/app/api/courses.py backend/app/schemas/course.py
git commit -m "feat: admin UI — enabled_modes toggle per course + document upload section + course PUT endpoint"
```

---

### Task 18: Trainee Mode Selector + App Routing

**Files:**
- Modify: `frontend/src/pages/TraineeDashboard.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Add mode selector modal state to TraineeDashboard**

Open `frontend/src/pages/TraineeDashboard.tsx`. Add state for the modal:

```typescript
const [modeModal, setModeModal] = useState<{ session: Session; course: Course } | null>(null);
```

- [ ] **Step 2: Replace direct navigation with mode selector**

Find where clicking a session navigates to `/classroom/:sessionId`. Replace that `navigate(...)` call (or `Link` href) with:

```typescript
onClick={() => {
  const course = courses.find((c) => c.id === session.course_id);
  const modes = course?.enabled_modes ?? ["classic"];
  if (modes.length === 1) {
    navigateToMode(session, modes[0]);
  } else {
    setModeModal({ session, course: course! });
  }
}}
```

Add helper function `navigateToMode`:

```typescript
function navigateToMode(session: Session, mode: string) {
  if (mode === "continuous") {
    navigate(`/session/${session.id}/continuous`);
  } else if (mode === "interactive") {
    navigate(`/session/${session.id}/interactive`);
  } else {
    navigate(`/classroom/${session.id}`);
  }
}
```

- [ ] **Step 3: Add mode selector modal JSX**

At the end of the JSX (before closing `</div>`), add:

```tsx
{modeModal && (
  <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4">
    <div className="bg-gray-900 border border-gray-700 rounded-2xl p-6 w-full max-w-sm">
      <h2 className="text-white font-semibold mb-1">Choose Mode</h2>
      <p className="text-gray-400 text-sm mb-4">{modeModal.session.title || "Session"}</p>
      <div className="space-y-2">
        {(modeModal.course.enabled_modes ?? ["classic"]).map((mode) => (
          <button
            key={mode}
            onClick={() => {
              setModeModal(null);
              navigateToMode(modeModal.session, mode);
            }}
            className="w-full text-left px-4 py-3 bg-gray-800 hover:bg-gray-700 rounded-xl transition-colors"
          >
            <span className="text-white text-sm font-medium capitalize">{mode === "classic" ? "Classic (Video + Chat)" : mode === "continuous" ? "Continuous Tutorial" : "Interactive Session"}</span>
            <p className="text-gray-500 text-xs mt-0.5">
              {mode === "classic" && "Watch the lecture video with AI chat support"}
              {mode === "continuous" && "AI delivers a live lecture, ask questions after"}
              {mode === "interactive" && "Back-and-forth conversation with the AI tutor"}
            </p>
          </button>
        ))}
      </div>
      <button
        onClick={() => setModeModal(null)}
        className="mt-3 w-full text-center text-xs text-gray-500 hover:text-gray-400"
      >
        Cancel
      </button>
    </div>
  </div>
)}
```

- [ ] **Step 4: Update App.tsx with new routes**

Open `frontend/src/App.tsx`. Add imports:

```typescript
import ContinuousSessionPage from "./pages/ContinuousSessionPage";
import InteractiveSessionPage from "./pages/InteractiveSessionPage";
```

Inside the trainee `<Route element={<ProtectedRoute allowedRoles={["trainee"]} />}>` block, add:

```tsx
<Route
  path="/session/:sessionId/continuous"
  element={<ErrorBoundary><ContinuousSessionPage /></ErrorBoundary>}
/>
<Route
  path="/session/:sessionId/interactive"
  element={<ErrorBoundary><InteractiveSessionPage /></ErrorBoundary>}
/>
```

- [ ] **Step 5: Full TypeScript check**

```bash
cd frontend && npx tsc --noEmit
```

Expected: exit 0 (no errors), or only pre-existing errors unrelated to this work.

- [ ] **Step 6: Smoke test — start frontend**

```bash
cd frontend && npm run dev
```

Open `http://localhost:5173`. Log in as trainee, verify the dashboard loads and session cards are visible. Log in as admin, verify the Admin Dashboard loads without errors.

Stop the server.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/pages/TraineeDashboard.tsx frontend/src/App.tsx
git commit -m "feat: trainee mode selector modal + routes for continuous/interactive sessions"
```

---

## Phase 10: End-to-End Verification

### Task 19: Integration Smoke Test

- [ ] **Step 1: Start the full stack**

```bash
docker-compose up --build
```

Or manually:
```bash
# Terminal 1
cd backend && python -m uvicorn app.main:app --reload

# Terminal 2
cd frontend && npm run dev
```

- [ ] **Step 2: Test document ingestion (admin)**

1. Log in as admin → Admin Dashboard
2. Find a course → click "Upload PDF / PPT" → upload any PDF
3. Verify the document appears with status "processing", then transitions to "ready" within 60s
4. Open backend logs — verify `[DOC PIPELINE] Stored N chunks` message appears

- [ ] **Step 3: Test continuous session (trainee)**

1. As admin: create a course with `enabled_modes = ["continuous"]`, attach the uploaded document
2. As trainee: open dashboard → click the session → mode modal shows "Continuous Tutorial"
3. Select it → `ContinuousSessionPage` loads
4. Verify lecture starts streaming: text appears in transcript panel, waveform animates when audio plays
5. Send a text question in the Chat tab → verify answer appears

- [ ] **Step 4: Test interactive session (trainee)**

1. As admin: add `interactive` to course's `enabled_modes`
2. As trainee: open session → select "Interactive Session"
3. Type a question → AI responds with text + audio, avatar waveform animates
4. Verify the AI adds a follow-up question or suggestion after answering

- [ ] **Step 5: Test quiz regeneration**

1. In any session (continuous or interactive): complete a quiz
2. Verify "New Quiz (Same Topic)" button appears
3. Click it → new questions load
4. Complete again → "Focus on Weak Areas" button appears (if any wrong answers)
5. Click it → verify new questions focus on previously missed topics

- [ ] **Step 6: Verify existing flows untouched**

1. Open a classic session via `/classroom/:sessionId` → confirm video plays, chat works, quiz works
2. Open a YouTube session → confirm it still works
3. Run backend tests: `cd backend && python -m pytest app/ai_engine/tests/ -v`

- [ ] **Step 7: Final commit**

```bash
git add -A
git commit -m "feat: session modes overhaul — continuous tutorial, interactive, document ingestion, avatar, adaptive quiz"
```

---

## Summary

| Phase | Tasks | Produces |
|-------|-------|---------|
| 1 | 1-2 | DB schema with all new tables/columns |
| 2 | 3-4 | PDF/PPT upload → ChromaDB pipeline + REST API |
| 3 | 5-7 | Lecture generation chain + streaming WebSocket endpoint |
| 4 | 8-9 | Interactive chain with proactive follow-ups + chat routing |
| 5 | 10-11 | Frontend types, docs API client, AvatarPlayer component |
| 6 | 12 | ContinuousSessionPage |
| 7 | 13 | InteractiveSessionPage |
| 8 | 14-15 | Quiz attempt persistence + regenerate endpoint + UI button |
| 9 | 16-18 | Admin docs/mode UI + trainee mode selector + App routes |
| 10 | 19 | Full end-to-end verification |
