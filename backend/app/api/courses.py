import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database.base import get_db
from app.db import models
from app.schemas import course as course_schemas
from app.api.deps import get_current_user

router = APIRouter()

# 1. Removed response_model from the decorator
@router.post("/") 
def create_course(
    course_in: course_schemas.CourseCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Create a new course. Only admins can do this.
    """
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to create courses."
        )
    
    new_course = models.Course(
        title=course_in.title,
        description=course_in.description
    )
    db.add(new_course)
    db.commit()
    db.refresh(new_course)
    
    return {
        "id": str(new_course.id),
        "title": new_course.title,
        "description": new_course.description
    }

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