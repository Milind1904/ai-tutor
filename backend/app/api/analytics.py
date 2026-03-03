from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.models import TestResult 
from app.api.deps import get_db, get_current_user

router = APIRouter(prefix="/analytics", tags=["Student Analytics"])

@router.get("/user/")
async def get_user_analytics(
    db: Session = Depends(get_db), 
    current_user = Depends(get_current_user)
):
    # Fetch all quiz results for the currently authenticated user
    results = db.query(TestResult).filter(TestResult.user_id == current_user.id).all()

    if not results:
        return {
            "total_quizzes_taken": 0,
            "overall_average_percentage": 0.0,
            "history": []
        }

    total_score = sum(r.score for r in results)
    total_questions = sum(r.total_questions for r in results)
    
    # Calculate overall accuracy
    overall_percentage = (total_score / total_questions * 100) if total_questions > 0 else 0

    # Format history for frontend charts (e.g., Chart.js or Recharts)
    history = [
        {
            "session_id": str(r.session_id),
            "score": r.score,
            "total": r.total_questions,
            "percentage": round((r.score / r.total_questions) * 100, 2)
        }
        for r in results
    ]

    return {
        "user_id": str(current_user.id),
        "total_quizzes_taken": len(results),
        "overall_average_percentage": round(overall_percentage, 2),
        "history": history
    }