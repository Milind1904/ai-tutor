import asyncio
import base64
import logging
import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from sqlalchemy.orm import Session as DBSession
from typing import List

from app.database.base import get_db
from app.db import models
from app.schemas import session as session_schemas
from app.api.deps import get_current_user
from app.api.utils import tts_or_empty, strip_markdown

logger = logging.getLogger(__name__)

UPLOAD_DIR = "uploads/videos"

router = APIRouter()

@router.post("/") 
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
    
    # 4. Return a dictionary to safely bypass Pydantic response validation
    return {
        "id": str(new_session.id),
        "course_id": str(new_session.course_id),
        "video_s3_key": new_session.video_s3_key,
        "title": new_session.title,
    }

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
    return sessions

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
    session_record = db.query(models.Session).filter(models.Session.id == session_id).first()

    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    return session_record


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
    db: DBSession = Depends(get_db),
):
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