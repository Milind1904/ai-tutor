import asyncio
import base64
import logging
import os
import threading
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from sqlalchemy.orm import Session as DBSession
from typing import List, Optional

from app.database.base import get_db
from app.db import models
from app.schemas import session as session_schemas
from app.api.deps import get_current_user
from app.api.utils import tts_or_empty, strip_markdown
from app.api._mode import (
    ModeValidationError,
    SessionContextError,
    get_session_course_or_404,
    resolve_mode,
)

logger = logging.getLogger(__name__)

UPLOAD_DIR = "uploads/videos"

router = APIRouter()


def _session_payload(session_record: models.Session, course: models.Course):
    return {
        "id": session_record.id,
        "course_id": session_record.course_id,
        "video_s3_key": session_record.video_s3_key,
        "transcript_text_id": session_record.transcript_text_id,
        "title": session_record.title,
        "session_type": session_record.session_type or "classic",
        "target_duration_mins": course.target_duration_mins,
        "qa_enabled": True if course.qa_enabled is None else course.qa_enabled,
        "quiz_enabled": True if course.quiz_enabled is None else course.quiz_enabled,
        "admin_instructions": course.admin_instructions,
    }


@router.post("/", response_model=session_schemas.SessionResponse)
def create_session(
    session_in: session_schemas.SessionCreate,
    db: DBSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Create a new session (links a video to a course). Only admins can do this.
    """
    # 1. Security Check
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to create sessions."
        )

    # 2. Verify the course actually exists
    course = db.query(models.Course).filter(models.Course.id == session_in.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    # 3. Save the Session (Only using columns that exist in the DB)
    new_session = models.Session(
        id=uuid.uuid4(),
        course_id=session_in.course_id,
        video_s3_key=getattr(session_in, 'video_url', 'sample.mp4'),
        title=session_in.title if session_in.title else None,
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    return _session_payload(new_session, course)

@router.get("/course/{course_id}", response_model=List[session_schemas.SessionResponse])
def get_sessions_for_course(
    course_id: uuid.UUID,
    db: DBSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retrieve all sessions (videos) belonging to a specific course.
    Both Admins and Trainees can view these.
    """
    sessions = db.query(models.Session).filter(models.Session.course_id == course_id).all()
    course = db.query(models.Course).filter(models.Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return [_session_payload(session_record, course) for session_record in sessions]

@router.get("/{session_id}", response_model=session_schemas.SessionResponse)
def get_session_by_id(
    session_id: uuid.UUID,
    db: DBSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Fetches a single session by its ID.
    Crucial for direct URL access and bookmarking on the frontend.
    """
    try:
        session_record, course = get_session_course_or_404(db, session_id)
    except SessionContextError:
        raise HTTPException(status_code=404, detail="Session not found")

    return _session_payload(session_record, course)


@router.delete("/{session_id}", status_code=204)
def delete_session(
    session_id: uuid.UUID,
    db: DBSession = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Delete a session and all associated data (admin only).
    Removes: ChromaDB embeddings, video files on disk, chat history,
    test results, and the session row itself.
    """
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required.")

    session_record = db.query(models.Session).filter(models.Session.id == session_id).first()
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    chroma_key = (
        session_record.video_s3_key.split(".")[0]
        if session_record.video_s3_key
        else None
    )

    # 1. Delete ChromaDB embeddings
    if chroma_key:
        try:
            import chromadb
            client = chromadb.PersistentClient(path="./chroma_data")
            col = client.get_collection("lecture_transcripts")
            ids = col.get(where={"session_id": chroma_key})["ids"]
            if ids:
                col.delete(ids=ids)
        except Exception:
            pass  # Collection may not exist yet; not fatal

    # 2. Delete video files from disk
    if session_record.video_s3_key:
        for ext in [session_record.video_s3_key, session_record.video_s3_key.rsplit(".", 1)[0] + ".wav"]:
            path = os.path.join(UPLOAD_DIR, ext if "." in ext else ext)
            try:
                os.remove(path)
            except FileNotFoundError:
                pass

    # 3. Delete dependent rows
    db.query(models.QuizAttempt).filter(models.QuizAttempt.session_id == session_id).delete(synchronize_session=False)
    db.query(models.ChatHistory).filter(models.ChatHistory.session_id == session_id).delete(synchronize_session=False)
    db.query(models.TestResult).filter(models.TestResult.session_id == session_id).delete(synchronize_session=False)

    # 4. Delete session row
    db.delete(session_record)
    db.commit()

    return Response(status_code=204)


@router.websocket("/{session_id}/lecture")
async def websocket_lecture(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(...),
    mode: Optional[str] = Query(None),
    db: DBSession = Depends(get_db),
):
    try:
        get_current_user(token=token, db=db)
    except Exception:
        await websocket.close(code=1008)
        return

    try:
        session_record, course = get_session_course_or_404(db, session_id)
        resolved_mode = resolve_mode(course, mode)
    except (SessionContextError, ModeValidationError) as exc:
        await websocket.close(code=1008, reason=str(exc))
        return

    if resolved_mode != "continuous":
        await websocket.close(code=1008, reason="Not a continuous session")
        return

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

    await websocket.accept()

    if not chroma_keys:
        await websocket.send_json({
            "type": "error",
            "message": "No processed course material is available for this lecture yet.",
        })
        await websocket.close(code=1000)
        return

    await websocket.send_json({"type": "lecture_start", "session_id": session_id})

    try:
        from app.ai_engine.chains.lecture_chain import stream_lecture_paragraphs

        loop = asyncio.get_running_loop()
        paragraph_queue: asyncio.Queue = asyncio.Queue()
        done = object()
        stop = threading.Event()

        def produce_paragraphs():
            try:
                for paragraph in stream_lecture_paragraphs(
                    chroma_keys=chroma_keys,
                    target_duration_mins=course.target_duration_mins or 15,
                    admin_instructions=course.admin_instructions or "",
                ):
                    if stop.is_set():
                        break
                    loop.call_soon_threadsafe(paragraph_queue.put_nowait, paragraph)
            except Exception as exc:
                loop.call_soon_threadsafe(paragraph_queue.put_nowait, exc)
            finally:
                loop.call_soon_threadsafe(paragraph_queue.put_nowait, done)

        producer_task = asyncio.create_task(asyncio.to_thread(produce_paragraphs))
        index = 0
        while True:
            paragraph = await paragraph_queue.get()
            if paragraph is done:
                break
            if isinstance(paragraph, Exception):
                raise paragraph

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

        await producer_task
        await websocket.send_json({"type": "lecture_done", "total": index})

    except WebSocketDisconnect:
        stop.set()
        pass
    except Exception as e:
        logger.error(f"Lecture WebSocket error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
