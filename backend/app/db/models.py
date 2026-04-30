from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, Boolean
from sqlalchemy.dialects.postgresql import UUID, ARRAY, JSONB
from sqlalchemy.sql import func
import uuid
from app.database.base import Base

class User(Base):
    __tablename__ = "users"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String)
    role = Column(String, default="admin")
    created_at = Column(DateTime, server_default=func.now())

class Course(Base):
    __tablename__ = "courses"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    title = Column(String, index=True)
    description = Column(Text)
    instructor_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    enabled_modes = Column(ARRAY(String), server_default="{classic}")
    target_duration_mins = Column(Integer, nullable=True)
    qa_enabled = Column(Boolean, default=True, server_default="true")
    quiz_enabled = Column(Boolean, default=True, server_default="true")
    admin_instructions = Column(Text, nullable=True)

class Session(Base):
    __tablename__ = "sessions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id"))
    video_s3_key = Column(String)
    transcript_text_id = Column(String)
    title = Column(String, nullable=True)
    session_type = Column(String, default="classic", server_default="classic")  # classic | continuous | interactive
    target_duration_mins = Column(Integer, nullable=True)
    qa_enabled = Column(Boolean, default=False, server_default="false")
    quiz_enabled = Column(Boolean, default=True, server_default="true")
    admin_instructions = Column(Text, nullable=True)

class YouTubeSession(Base):
    __tablename__ = "youtube_sessions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    youtube_url = Column(String, nullable=False)
    video_id = Column(String, nullable=False)
    title = Column(String, nullable=True)
    transcript_text_id = Column(String, nullable=True)
    status = Column(String, default="processing")  # "processing" | "ready" | "failed"
    created_at = Column(DateTime, server_default=func.now())

class ChatHistory(Base):
    __tablename__ = "chat_history"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=True)
    youtube_session_id = Column(UUID(as_uuid=True), ForeignKey("youtube_sessions.id"), nullable=True)
    message_content = Column(Text)
    sender = Column(String)
    timestamp = Column(DateTime, server_default=func.now())

class TestResult(Base):
    __tablename__ = "test_results"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"))
    score = Column(Integer)
    total_questions = Column(Integer)

class Document(Base):
    __tablename__ = "documents"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    title = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_type = Column(String, nullable=False)   # pdf | ppt | pptx
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id"), nullable=True)
    chroma_key = Column(String, nullable=False)  # e.g. "doc_{id}"
    status = Column(String, default="processing", server_default="processing")  # processing | ready | error
    uploaded_at = Column(DateTime, server_default=func.now())
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    trainee_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    questions = Column(JSONB, nullable=False)
    answers = Column(JSONB, nullable=False)
    score = Column(Integer, nullable=False)
    wrong_topics = Column(JSONB, default=list, server_default="[]")
    created_at = Column(DateTime, server_default=func.now())
