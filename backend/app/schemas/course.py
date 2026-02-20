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
class CourseResponse(CourseBase):
    id: UUID
    created_by: UUID
    created_at: datetime

    class Config:
        from_attributes = True  # Allows Pydantic to read SQLAlchemy models