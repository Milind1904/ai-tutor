from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime

# Shared properties
class SessionBase(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    course_id: UUID
    video_url: str

# Properties to receive on session creation
class SessionCreate(SessionBase):
    pass

# Properties to return to the client
class SessionResponse(BaseModel):
    id: UUID
    course_id: UUID
    video_s3_key: Optional[str] = None
    transcript_text_id: Optional[str] = None
    title: Optional[str] = None

    class Config:
        from_attributes = True