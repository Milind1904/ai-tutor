from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import auth, videos, courses, sessions, chat, quiz, youtube, documents
from app.api import analytics
from app.core.config import settings

app = FastAPI(title="AI Tutor Backend")

cors_origins = list(dict.fromkeys([
    settings.FRONTEND_URL,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]))
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Application Startup Event ---
@app.on_event("startup")
async def startup_event():
    from app.database.base import engine, Base
    from app.db import models  # ensure all models are registered
    Base.metadata.create_all(bind=engine)

    print("Starting server and preloading AI Models into memory...")
    try:
        from app.ai_engine.voice.stt import preload_model
        preload_model()
        print("AI Models successfully loaded!")
    except Exception as e:
        print(f"Warning: Could not load AI models. Error: {e}")

    try:
        from app.ai_engine.ingestion.embedder import warm_embedding_model
        warm_embedding_model()
        print("Embedding model successfully warmed!")
    except Exception as e:
        print(f"Warning: Could not warm embedding model. Error: {e}")

    try:
        from app.services.document_tasks import resume_processing_documents
        resume_processing_documents()
    except Exception as e:
        print(f"Warning: Could not resume processing documents. Error: {e}")


app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(videos.router, prefix="/admin", tags=["Video Management"])
app.include_router(courses.router, prefix="/courses", tags=["Course Management"])
app.include_router(sessions.router, prefix="/sessions", tags=["Session Management"])
app.include_router(quiz.router, prefix="/quiz", tags=["Assessments"])
app.include_router(chat.router, prefix="/chat", tags=["Real-Time Chat"])
app.include_router(analytics.router)
app.include_router(youtube.router, prefix="/youtube", tags=["YouTube"])
app.include_router(documents.router, prefix="/documents", tags=["Documents"])

@app.get("/")
def read_root():
    return {"message": "System is running"}
