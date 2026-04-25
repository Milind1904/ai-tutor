from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import List
from sqlalchemy.orm import Session
from app.db.models import TestResult 
from app.api.deps import get_db, get_current_user
from app.ai_engine.chains.quiz_chain import QuizChain # Import the logic
from app.db import models # To query session info

router = APIRouter(tags=["Assessments"])

# --- 1. Pydantic Schemas ---

class QuizAnswerSchema(BaseModel):
    question: str
    user_answer: int      
    correct_answer: int   

class QuizSubmitSchema(BaseModel):
    session_id: str
    answers: List[QuizAnswerSchema]

# --- 2. API Endpoints ---
quiz_gen = QuizChain()

@router.get("/generate/{session_id}")
async def generate_quiz(
    session_id: str,
    num_questions: int = Query(default=10, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # 1. Verify the session exists in PostgreSQL
    session_record = db.query(models.Session).filter(models.Session.id == session_id).first()
    if not session_record:
        raise HTTPException(status_code=404, detail="Session not found")

    # 2. Guard: block quiz generation until pipeline has completed
    if not session_record.transcript_text_id:
        raise HTTPException(status_code=423, detail="Session is still processing. Try again once it is ready.")

    # 3. Derive the ChromaDB key (filename UUID without extension) — same logic as chat.py
    chroma_session_id = (
        session_record.video_s3_key.split(".")[0]
        if session_record.video_s3_key
        else session_id
    )

    # 3. Call the AI Orchestrator using the correct ChromaDB key
    try:
        quiz_data = quiz_gen.generate_quiz(session_id=chroma_session_id, num_questions=num_questions)
        return quiz_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Quiz Generation failed: {str(e)}")

@router.post("/submit")
async def submit_quiz(
    payload: QuizSubmitSchema,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user) 
):
    """
    Grades the quiz, calculates the score, and persists the result to PostgreSQL.
    """
    
    # 1. Secure Identity Verification 
    secure_user_id = current_user.id 
    
    # 2. Grade the quiz logic
    total_questions = len(payload.answers)
    score = sum(1 for ans in payload.answers if ans.user_answer == ans.correct_answer)
    percentage = (score / total_questions * 100) if total_questions > 0 else 0
    
    # 3. Database Persistence 
    try:
        db_result = TestResult(
            user_id=secure_user_id,
            session_id=payload.session_id,
            score=score,
            total_questions=total_questions
        )
        db.add(db_result)
        db.commit()  
        db.refresh(db_result)
    except Exception as e:
        db.rollback() 
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    
    # 4. Return the calculated grade to the frontend
    return {
        "message": "Quiz graded and saved successfully!",
        "user_id": str(secure_user_id),
        "score": score,
        "total": total_questions,
        "percentage": percentage
    }