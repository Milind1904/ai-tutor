import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session
from app.db.models import TestResult, QuizAttempt
from app.api.deps import get_db, get_current_user
from app.api._mode import (
    ModeValidationError,
    SessionContextError,
    get_session_course_or_404,
    resolve_mode,
)
from app.ai_engine.chains.quiz_chain import QuizChain
from app.db import models
from app.core.config import settings

router = APIRouter(tags=["Assessments"])
quiz_gen: Optional[QuizChain] = None


def get_quiz_chain() -> QuizChain:
    global quiz_gen
    if quiz_gen is None:
        quiz_gen = QuizChain(api_key=settings.GROQ_API_KEY)
    return quiz_gen


class QuizAnswerSchema(BaseModel):
    question: str
    user_answer: int
    correct_answer: int


class QuizSubmitSchema(BaseModel):
    session_id: str
    mode: Optional[str] = None
    answers: List[QuizAnswerSchema]
    questions: Optional[List[dict]] = None  # full question objects for persistence


class RegenerateRequest(BaseModel):
    mode: str  # 'fresh' | 'adaptive'
    session_mode: Optional[str] = None
    attempt_id: Optional[str] = None


def _resolve_http_mode(course: models.Course, requested_mode: Optional[str]) -> str:
    try:
        return resolve_mode(course, requested_mode)
    except ModeValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _get_session_context(db: Session, session_id: str):
    try:
        return get_session_course_or_404(db, session_id)
    except SessionContextError:
        raise HTTPException(status_code=404, detail="Session not found")


def _ensure_quiz_enabled(course: models.Course) -> None:
    if course.quiz_enabled is False:
        raise HTTPException(status_code=403, detail="Quiz is disabled for this course")


def _ensure_llm_configured() -> None:
    if not settings.GROQ_API_KEY:
        raise HTTPException(status_code=503, detail="Groq API key is not configured on the backend")


def _build_chroma_keys(db: Session, session_record: models.Session) -> List[str]:
    chroma_keys = []
    if session_record.video_s3_key and session_record.transcript_text_id:
        chroma_keys.append(session_record.video_s3_key.split(".")[0])

    docs = db.query(models.Document).filter(
        models.Document.course_id == session_record.course_id,
        models.Document.status == "ready",
    ).all()
    chroma_keys.extend(doc.chroma_key for doc in docs)
    return chroma_keys


def _raise_if_no_quiz_material(session_record: models.Session, chroma_keys: List[str]) -> None:
    if chroma_keys:
        return
    if not session_record.transcript_text_id:
        raise HTTPException(status_code=423, detail="Session is still processing.")
    raise HTTPException(status_code=400, detail="No knowledge base found for this session")


@router.get("/generate/{session_id}")
async def generate_quiz(
    session_id: str,
    num_questions: int = Query(default=10, ge=1, le=20),
    mode: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    session_record, course = _get_session_context(db, session_id)
    _resolve_http_mode(course, mode)
    _ensure_quiz_enabled(course)
    _ensure_llm_configured()
    chroma_keys = _build_chroma_keys(db, session_record)
    _raise_if_no_quiz_material(session_record, chroma_keys)

    try:
        quiz_data = get_quiz_chain().generate_quiz(session_id=chroma_keys, num_questions=num_questions)
        return quiz_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {str(e)}")


@router.post("/submit")
async def submit_quiz(
    payload: QuizSubmitSchema,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    total_questions = len(payload.answers)
    score = sum(1 for a in payload.answers if a.user_answer == a.correct_answer)
    percentage = (score / total_questions * 100) if total_questions > 0 else 0

    # Identify wrong topics from incorrect answers
    wrong_topics = [
        a.question[:80]
        for a in payload.answers
        if a.user_answer != a.correct_answer
    ]

    session_record, course = _get_session_context(db, payload.session_id)
    resolved_mode = _resolve_http_mode(course, payload.mode)
    _ensure_quiz_enabled(course)

    attempt_id = None
    if resolved_mode in ("continuous", "interactive"):
        attempt = QuizAttempt(
            id=uuid.uuid4(),
            session_id=session_record.id,
            trainee_id=current_user.id,
            questions=payload.questions or [a.model_dump() for a in payload.answers],
            answers=[a.model_dump() for a in payload.answers],
            score=score,
            wrong_topics=wrong_topics,
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)
        attempt_id = str(attempt.id)
    else:
        # Classic session: persist to TestResult as before
        try:
            db_result = TestResult(
                user_id=current_user.id,
                session_id=payload.session_id,
                score=score,
                total_questions=total_questions,
            )
            db.add(db_result)
            db.commit()
        except Exception as e:
            db.rollback()
            raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    return {
        "message": "Quiz graded successfully!",
        "score": score,
        "total": total_questions,
        "percentage": percentage,
        "attempt_id": attempt_id,
    }


@router.post("/{session_id}/regenerate")
async def regenerate_quiz(
    session_id: str,
    payload: RegenerateRequest,
    num_questions: int = Query(default=10, ge=1, le=20),
    session_mode: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    session_record, course = _get_session_context(db, session_id)
    _resolve_http_mode(course, payload.session_mode or session_mode)
    _ensure_quiz_enabled(course)
    _ensure_llm_configured()
    chroma_keys = _build_chroma_keys(db, session_record)
    _raise_if_no_quiz_material(session_record, chroma_keys)

    if payload.mode == "adaptive" and payload.attempt_id:
        attempt = db.query(QuizAttempt).filter(QuizAttempt.id == payload.attempt_id).first()
        if attempt and attempt.wrong_topics:
            topic_query = " ".join(attempt.wrong_topics[:5])
            try:
                quiz_data = get_quiz_chain().generate_quiz(
                    session_id=chroma_keys,
                    num_questions=num_questions,
                    topic_focus=topic_query,
                )
                return quiz_data
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Adaptive quiz generation failed: {str(e)}")

    # Fresh mode (or adaptive fallback)
    try:
        quiz_data = get_quiz_chain().generate_quiz(session_id=chroma_keys, num_questions=num_questions)
        return quiz_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {str(e)}")
