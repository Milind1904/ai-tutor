import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.database.base import get_db
from app.db import models
from app.schemas import course as course_schemas
from app.api.deps import get_current_user
from app.api._mode import ModeValidationError, normalize_enabled_modes

router = APIRouter()


def _course_payload(course: models.Course):
    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "instructor_id": course.instructor_id,
        "enabled_modes": course.enabled_modes or ["classic"],
        "target_duration_mins": course.target_duration_mins,
        "qa_enabled": True if course.qa_enabled is None else course.qa_enabled,
        "quiz_enabled": True if course.quiz_enabled is None else course.quiz_enabled,
        "admin_instructions": course.admin_instructions,
    }


@router.post("/", response_model=course_schemas.CourseResponse)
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

    try:
        enabled_modes = normalize_enabled_modes(course_in.enabled_modes)
    except ModeValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    
    new_course = models.Course(
        title=course_in.title,
        description=course_in.description,
        instructor_id=current_user.id,
        enabled_modes=enabled_modes,
        target_duration_mins=course_in.target_duration_mins,
        qa_enabled=True if course_in.qa_enabled is None else course_in.qa_enabled,
        quiz_enabled=True if course_in.quiz_enabled is None else course_in.quiz_enabled,
        admin_instructions=course_in.admin_instructions,
    )
    db.add(new_course)
    db.commit()
    db.refresh(new_course)
    
    return _course_payload(new_course)

@router.get("/", response_model=List[course_schemas.CourseResponse])
def get_courses(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retrieve all courses. Both Admins and Trainees can view courses.
    """
    courses = db.query(models.Course).all()
    return [_course_payload(course) for course in courses]


@router.put("/{course_id}", response_model=course_schemas.CourseResponse)
def update_course(
    course_id: uuid.UUID,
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
        try:
            course.enabled_modes = normalize_enabled_modes(course_in.enabled_modes)
        except ModeValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    if course_in.target_duration_mins is not None:
        course.target_duration_mins = course_in.target_duration_mins
    if course_in.qa_enabled is not None:
        course.qa_enabled = course_in.qa_enabled
    if course_in.quiz_enabled is not None:
        course.quiz_enabled = course_in.quiz_enabled
    if course_in.admin_instructions is not None:
        course.admin_instructions = course_in.admin_instructions
    db.commit()
    db.refresh(course)
    return _course_payload(course)
