from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.models import TestResult, User
from app.db.models import Session as DBSession 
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

@router.get("/admin/")
async def get_admin_analytics(
    db: Session = Depends(get_db), 
    current_user = Depends(get_current_user)
):
    """
    Fetches system-wide metrics for the Admin Dashboard.
    Strictly locked down to users with the 'admin' role.
    """
    # 1. Security Check (RBAC) - Kick out trainees
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")

    # 2. Query Global Metrics
    total_trainees = db.query(User).filter(User.role == "trainee").count()
    total_sessions = db.query(DBSession).count()
    
    # 3. Calculate Global Quiz Averages
    all_results = db.query(TestResult).all()
    total_quizzes = len(all_results)
    
    global_avg = 0.0
    if total_quizzes > 0:
        total_score = sum(r.score for r in all_results)
        total_questions = sum(r.total_questions for r in all_results)
        if total_questions > 0:
            global_avg = (total_score / total_questions) * 100

    return {
        "total_registered_trainees": total_trainees,
        "active_sessions": total_sessions,
        "total_quizzes_taken": total_quizzes,
        "global_average_score": round(global_avg, 2)
    }