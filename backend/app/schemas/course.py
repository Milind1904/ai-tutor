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
