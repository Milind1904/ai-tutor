import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database.base import get_db
from app.database import models
from app.schemas import course as course_schemas
from app.api.deps import get_current_user

router = APIRouter()

@router.post("/", response_model=course_schemas.CourseResponse)
def create_course(
    course_in: course_schemas.CourseCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Create a new course. Only admins can do this.
    """
    if current_user.role.value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to create courses."
        )
    
    new_course = models.Course(
        id=uuid.uuid4(),
        title=course_in.title,
        description=course_in.description,
        created_by=current_user.id  # Matches your exact DB model
    )
    db.add(new_course)
    db.commit()
    db.refresh(new_course)
    return new_course

@router.get("/", response_model=List[course_schemas.CourseResponse])
def get_courses(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retrieve all courses. Both Admins and Trainees can view courses.
    """
    courses = db.query(models.Course).all()
    return courses