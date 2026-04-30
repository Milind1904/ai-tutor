import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session
from app.db.models import TestResult, QuizAttempt
from app.api.deps import get_db, get_current_user
from app.ai_engine.chains.quiz_chain import QuizChain
from app.db import models

router = APIRouter(tags=["Assessments"])
quiz_gen = QuizChain()


class QuizAnswerSchema(BaseModel):
    question: str
    user_answer: int
    correct_answer: int


class QuizSubmitSchema(BaseModel):
    session_id: str
    answers: List[QuizAnswerSchema]
    questions: Optional[List[dict]] = None  # full question objects for persistence


class RegenerateRequest(BaseModel):
    mode: str  # 'fresh' | 'adaptive'
    attempt_id: Optional[str] = None


@router.get("/generate/{session_id}")
async def generate_quiz(
    session_id: str,
    num_questions: int = Query(default=10, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    session_record = db.query(models.Session).filter(models.Session.id == session_id).first()
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    if not session_record.transcript_text_id and session_record.session_type == "classic":
        raise HTTPException(status_code=423, detail="Session is still processing.")

    chroma_session_id = (
        session_record.video_s3_key.split(".")[0]
        if session_record.video_s3_key
        else session_id
    )

    try:
        quiz_data = quiz_gen.generate_quiz(session_id=chroma_session_id, num_questions=num_questions)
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

    # Save QuizAttempt (for new-mode sessions)
    session_record = db.query(models.Session).filter(
        models.Session.id == payload.session_id
    ).first()

    attempt_id = None
    if session_record and session_record.session_type in ("continuous", "interactive"):
        attempt = QuizAttempt(
            id=uuid.uuid4(),
            session_id=session_record.id,
            trainee_id=current_user.id,
            questions=payload.questions or [a.dict() for a in payload.answers],
            answers=[a.dict() for a in payload.answers],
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
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    session_record = db.query(models.Session).filter(models.Session.id == session_id).first()
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    # Build chroma keys for this session
    chroma_keys = []
    if session_record.video_s3_key and session_record.transcript_text_id:
        chroma_keys.append(session_record.video_s3_key.split(".")[0])
    docs = db.query(models.Document).filter(
        models.Document.course_id == session_record.course_id,
        models.Document.status == "ready",
    ).all()
    chroma_keys.extend(d.chroma_key for d in docs)

    if not chroma_keys:
        raise HTTPException(status_code=400, detail="No knowledge base found for this session")

    primary_key = chroma_keys[0]

    if payload.mode == "adaptive" and payload.attempt_id:
        attempt = db.query(QuizAttempt).filter(QuizAttempt.id == payload.attempt_id).first()
        if attempt and attempt.wrong_topics:
            topic_query = " ".join(attempt.wrong_topics[:5])
            try:
                quiz_data = quiz_gen.generate_quiz(
                    session_id=primary_key,
                    num_questions=num_questions,
                    topic_focus=topic_query,
                )
                return quiz_data
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Adaptive quiz generation failed: {str(e)}")

    # Fresh mode (or adaptive fallback)
    try:
        quiz_data = quiz_gen.generate_quiz(session_id=primary_key, num_questions=num_questions)
        return quiz_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {str(e)}")
