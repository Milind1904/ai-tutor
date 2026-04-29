from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
from datetime import datetime

class SessionBase(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    course_id: UUID
    video_url: str
    session_type: str = "classic"
    target_duration_mins: Optional[int] = None
    qa_enabled: bool = False
    quiz_enabled: bool = True
    admin_instructions: Optional[str] = None

class SessionCreate(SessionBase):
    pass

class SessionResponse(BaseModel):
    id: UUID
    course_id: UUID
    video_s3_key: Optional[str] = None
    transcript_text_id: Optional[str] = None
    title: Optional[str] = None
    session_type: str = "classic"
    target_duration_mins: Optional[int] = None
    qa_enabled: bool = False
    quiz_enabled: bool = True
    admin_instructions: Optional[str] = None

    class Config:
        from_attributes = True
