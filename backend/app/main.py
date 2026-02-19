from fastapi import FastAPI
from app.api import auth, videos  # <-- Add videos here
from app.database.base import engine, Base

app = FastAPI(title="AI Tutor Backend")

# Existing Auth Router
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])

# NEW: Video Router
app.include_router(videos.router, prefix="/admin", tags=["Video Management"])

@app.get("/")
def read_root():
    return {"message": "System is running"}