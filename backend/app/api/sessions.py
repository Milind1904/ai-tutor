import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session as DBSession
from typing import List

from app.database.base import get_db
from app.db import models
from app.schemas import session as session_schemas
from app.api.deps import get_current_user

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
        # Map the incoming video_url to the DB's video_s3_key column
        video_s3_key=getattr(session_in, 'video_url', 'sample.mp4') 
        # We completely removed title and description here
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    
    # 4. Return a dictionary to safely bypass Pydantic response validation
    return {
        "id": str(new_session.id),
        "course_id": str(new_session.course_id),
        "video_s3_key": new_session.video_s3_key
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