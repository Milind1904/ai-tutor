from pydantic import BaseModel
from typing import Literal, Optional
from uuid import UUID

class SessionBase(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    course_id: UUID
    video_url: str
    # Deprecated: runtime mode now comes from Course.enabled_modes + request mode.
    session_type: Literal["classic", "continuous", "interactive"] = "classic"
    # Deprecated: new writes store these fields on Course.
    target_duration_mins: Optional[int] = None
    qa_enabled: bool = True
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
    session_type: Literal["classic", "continuous", "interactive"] = "classic"
    # Effective course-level values. Deprecated session columns remain in DB only.
    target_duration_mins: Optional[int] = None
    qa_enabled: bool = True
    quiz_enabled: bool = True
    admin_instructions: Optional[str] = None

    class Config:
        from_attributes = True
