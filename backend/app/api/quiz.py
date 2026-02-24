import os
import json
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Dict
from groq import Groq
import chromadb

router = APIRouter()

# 1. Initialize Clients
# Note: Adjust the ChromaDB path if your embedder saves it somewhere else (e.g., "./db/chroma")
chroma_client = chromadb.PersistentClient(path="./chroma_data") 
groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# 2. Data Models
class QuizSubmission(BaseModel):
    session_id: str
    answers: Dict[str, str]  # Example: {"Question 1": "User's Answer"}

# ---------------------------------------------------------
# 3. THE GENERATION API (RAG + LLM)
# ---------------------------------------------------------
@router.get("/generate/{session_id}")
async def generate_quiz(session_id: str):
    """
    Retrieves the lecture transcript for a specific video session
    and asks the AI to generate a multiple-choice quiz.
    """
    try:
        # A. Fetch transcript chunks from the Vector DB
        collection = chroma_client.get_collection(name="lecture_transcripts")
        
        # We filter by the session_id to only get text from THIS specific video
        results = collection.get(where={"session_id": session_id})
        
        if not results or not results['documents']:
            raise HTTPException(status_code=404, detail="No transcript found for this video.")
            
        # Combine all the chunks back into a single text block
        full_transcript = " ".join(results['documents'])
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    # B. Build the strict JSON prompt for Llama 3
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
        # C. Call Groq for blazing-fast inference
        response = groq_client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant", # Fast, reliable, and great at JSON formatting
            temperature=0.3, # Low temperature so it doesn't hallucinate outside the transcript
        )
        
        # D. Parse the string response back into actual JSON for the frontend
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
async def submit_quiz(submission: QuizSubmission):
    """
    Receives the user's answers and calculates a score.
    (PostgreSQL database insertion will go here)
    """
    # For now, we will return a mock success response so the Frontend Lead can test
    return {
        "message": "Quiz submitted successfully!",
        "session_id": submission.session_id,
        "status": "graded"
    }
