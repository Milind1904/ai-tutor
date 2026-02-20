import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session as DBSession
from typing import List

from app.database.base import get_db
from app.database import models
from app.schemas import session as session_schemas
from app.api.deps import get_current_user

router = APIRouter()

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
    if current_user.role.value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to create sessions."
        )

    # 2. Verify the course actually exists
    course = db.query(models.Course).filter(models.Course.id == session_in.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    # 3. Save the Session
    new_session = models.Session(
        id=uuid.uuid4(),
        course_id=session_in.course_id,
        title=session_in.title,
        description=session_in.description,
        video_url=session_in.video_url
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    return new_session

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