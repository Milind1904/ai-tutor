from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime

# Shared properties
class CourseBase(BaseModel):
    title: str
    description: Optional[str] = None

# Properties to receive on course creation
class CourseCreate(CourseBase):
    pass

# Properties to return to the client
class CourseResponse(BaseModel):
    id: UUID
    title: str
    description: Optional[str] = None
    instructor_id: Optional[UUID] = None  

    class Config:
        from_attributes = True # Allows Pydantic to read SQLAlchemy models