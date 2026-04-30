from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID

class CourseBase(BaseModel):
    title: str
    description: Optional[str] = None

class CourseCreate(CourseBase):
    enabled_modes: Optional[List[str]] = None
    target_duration_mins: Optional[int] = None
    qa_enabled: Optional[bool] = None
    quiz_enabled: Optional[bool] = None
    admin_instructions: Optional[str] = None

class CourseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    enabled_modes: Optional[List[str]] = None
    target_duration_mins: Optional[int] = None
    qa_enabled: Optional[bool] = None
    quiz_enabled: Optional[bool] = None
    admin_instructions: Optional[str] = None

class CourseResponse(BaseModel):
    id: UUID
    title: str
    description: Optional[str] = None
    instructor_id: Optional[UUID] = None
    enabled_modes: Optional[List[str]] = None
    target_duration_mins: Optional[int] = None
    qa_enabled: bool = True
    quiz_enabled: bool = True
    admin_instructions: Optional[str] = None

    class Config:
        from_attributes = True
