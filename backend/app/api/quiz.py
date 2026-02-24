import os
import json
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List
from groq import Groq
import chromadb
from sqlalchemy.orm import Session

# Your exact database paths based on the grep commands!
from app.database import models
from app.database.base import get_db 

router = APIRouter()

# 1. Initialize Clients
chroma_client = chromadb.PersistentClient(path="./chroma_data") 
groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# 2. Data Models
class AnsweredQuestion(BaseModel):
    question: str
    user_answer: str
    correct_answer: str

class QuizSubmission(BaseModel):
    session_id: str
    user_id: int
    answers: List[AnsweredQuestion]

# ---------------------------------------------------------
# 3. THE GENERATION API (RAG + LLM)
# ---------------------------------------------------------
@router.get("/generate/{session_id}")
async def generate_quiz(session_id: str):
    try:
        collection = chroma_client.get_collection(name="lecture_transcripts")
        results = collection.get(where={"session_id": session_id})
        
        if not results or not results['documents']:
            raise HTTPException(status_code=404, detail="No transcript found for this video.")
            
        full_transcript = " ".join(results['documents'])
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    prompt = f"""
    You are an expert AI Tutor. Based ONLY on the following lecture transcript, generate 3 multiple-choice questions.
    You must respond STRICTLY with a JSON array of objects. Do not include markdown formatting, backticks, or any other text.
    
    CRITICAL: The "options" array MUST contain actual descriptive text for each choice, not just the letters A, B, C, D. The "answer" field must exactly match the text of the correct option.
    
    Required Format Example: 
    [
      {{"question": "What color is the sky?", "options": ["Red", "Blue", "Green", "Yellow"], "answer": "Blue"}}
    ]
    
    Transcript: {full_transcript}
    """
    
    try:
        response = groq_client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant",
            temperature=0.3,
        )
        
        raw_text = response.choices[0].message.content.strip()
        quiz_json = json.loads(raw_text)
        
        return {
            "session_id": session_id, 
            "quiz": quiz_json
        }
        
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="AI failed to return valid JSON.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI generation failed: {str(e)}")

# ---------------------------------------------------------
# 4. THE GRADING API 
# ---------------------------------------------------------
@router.post("/submit")
async def submit_quiz(submission: QuizSubmission, db: Session = Depends(get_db)):
    correct_count = 0
    total_questions = len(submission.answers)
    
    # 1. Grade the submission
    for item in submission.answers:
        if item.user_answer.strip().lower() == item.correct_answer.strip().lower():
            correct_count += 1
            
    # 2. Store in the TestResults table
    new_result = models.TestResult(
        user_id=submission.user_id,
        session_id=submission.session_id,
        score=correct_count,
        total_questions=total_questions
    )
    
    try:
        db.add(new_result)
        db.commit()
        db.refresh(new_result)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save score: {str(e)}")

    # 3. Return the final grade
    return {
        "message": "Quiz graded and saved successfully!",
        "result_id": new_result.id,
        "score": correct_count,
        "total": total_questions,
        "percentage": round((correct_count / total_questions) * 100, 1) if total_questions > 0 else 0
    }
