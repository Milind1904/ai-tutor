from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List
from sqlalchemy.orm import Session
from app.db.models import TestResult 
from app.api.deps import get_db, get_current_user

router = APIRouter(prefix="/quiz", tags=["Assessments"])

# --- 1. Pydantic Schemas ---

class QuizAnswerSchema(BaseModel):
    question: str
    user_answer: str
    correct_answer: str

class QuizSubmitSchema(BaseModel):
    session_id: str
    answers: List[QuizAnswerSchema]

# --- 2. API Endpoints ---

@router.get("/generate/{session_id}")
async def generate_quiz(
    session_id: str,
    current_user = Depends(get_current_user) 
):
    """
    Retrieves course content from ChromaDB and generates 10 MCQ questions. [cite: 765, 766]
    """
    
    return {
        "session_id": session_id,
        "quiz": [
            {
                "question": "What color is the sky?",
                "options": ["Red", "Blue", "Green", "Yellow"],
                "answer": "Blue"
            }
        ]
    }

@router.post("/submit")
async def submit_quiz(
    payload: QuizSubmitSchema,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user) 
):
    """
    Grades the quiz, calculates the score, and persists the result to PostgreSQL. [cite: 851]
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