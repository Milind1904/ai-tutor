from fastapi import FastAPI
from app.api import auth, videos
from app.database.base import engine, Base
from app.api import auth, videos, courses  
from app.api import auth, videos, courses, sessions
from app.api import auth, videos, courses, sessions, chat
from app.api import quiz
from app.api import chat

app = FastAPI(title="AI Tutor Backend")

# --- NEW: Application Startup Event ---
@app.on_event("startup")
async def startup_event():
    print("🚀 Starting server and preloading AI Models into memory...")
    try:
        from app.ai_engine.voice.stt import preload_model
        preload_model()
        print("✅ AI Models successfully loaded!")
    except Exception as e:
        print(f"⚠️ Warning: Could not load AI models. Error: {e}")

# Include the routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(videos.router, prefix="/admin", tags=["Video Management"])
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(videos.router, prefix="/admin", tags=["Video Management"])
app.include_router(courses.router, prefix="/courses", tags=["Course Management"]) 
app.include_router(sessions.router, prefix="/sessions", tags=["Session Management"])
app.include_router(chat.router, prefix="/ws/chat", tags=["Real-Time Chat"])
app.include_router(quiz.router, prefix="/quiz", tags=["Assessments"])
app.include_router(chat.router, prefix="/chat", tags=["Real-Time Chat"])

@app.get("/")
def read_root():
    return {"message": "System is running"}