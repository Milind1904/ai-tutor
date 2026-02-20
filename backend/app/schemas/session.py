from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime

# Shared properties
class SessionBase(BaseModel):
    title: str
    description: Optional[str] = None
    course_id: UUID
    video_url: str  

# Properties to receive on session creation
class SessionCreate(SessionBase):
    pass

# Properties to return to the client
class SessionResponse(SessionBase):
    id: UUID
    created_at: datetime
    transcript_text: Optional[str] = None

    class Config:
        from_attributes = True 