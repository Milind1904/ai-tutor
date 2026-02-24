import uuid
from datetime import datetime
from sqlalchemy import Column, String, ForeignKey, Text, Integer, DateTime, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import enum
from app.database.base import Base

# --- Enums for strict type control ---
class UserRole(str, enum.Enum):
    ADMIN = "admin"
    TRAINEE = "trainee"

class MessageSender(str, enum.Enum):
    USER = "user"
    AI = "ai"

# --- 1. User Management ---
class User(Base):
    __tablename__ = "users"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(Enum(UserRole), default=UserRole.TRAINEE, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    enrollments = relationship("Enrollment", back_populates="user")
    chat_history = relationship("ChatLog", back_populates="user")
    quiz_submissions = relationship("QuizSubmission", back_populates="user")
    feedback = relationship("Feedback", back_populates="user")

# --- 2. Course & Content ---
class Course(Base):
    __tablename__ = "courses"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String, nullable=False, index=True)
    description = Column(Text, nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    sessions = relationship("Session", back_populates="course", cascade="all, delete-orphan")
    enrollments = relationship("Enrollment", back_populates="course")

class Session(Base):
    __tablename__ = "sessions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    
    # Video & AI Data
    video_url = Column(String, nullable=False) # Path to S3 or local storage
    transcript_text = Column(Text, nullable=True) # Full text backup
    created_at = Column(DateTime, default=datetime.utcnow)

    course = relationship("Course", back_populates="sessions")
    chats = relationship("ChatLog", back_populates="session")
    quizzes = relationship("QuizSubmission", back_populates="session")

class Enrollment(Base):
    __tablename__ = "enrollments"
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True)
    course_id = Column(UUID(as_uuid=True), ForeignKey("courses.id"), primary_key=True)
    enrolled_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="enrollments")
    course = relationship("Course", back_populates="enrollments")

# --- 3. Interaction & AI History ---
class ChatLog(Base):
    __tablename__ = "chat_logs"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    sender = Column(Enum(MessageSender), nullable=False)
    message_content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    audio_url = Column(String, nullable=True)

    session = relationship("Session", back_populates="chats")
    user = relationship("User", back_populates="chat_history")

# --- 4. Assessments & Analytics ---
class QuizSubmission(Base):
    __tablename__ = "quiz_submissions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=False)
    score = Column(Integer, nullable=False)
    total_questions = Column(Integer, default=10)
    questions_snapshot = Column(Text, nullable=False) 
    submitted_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="quiz_submissions")
    session = relationship("Session", back_populates="quizzes")
    
class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=False)
    rating = Column(Integer, nullable=False) # 1-5 Stars
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="feedback")
class TestResult(Base):
    __tablename__ = "test_results"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    session_id = Column(String, index=True)
    score = Column(Integer)
    total_questions = Column(Integer)
