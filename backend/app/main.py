from fastapi import FastAPI
from app.api import auth
from app.database.base import engine, Base

# Create the app
app = FastAPI(title="AI Tutor Backend")

# Include the login router
# This means the login URL will be: http://localhost:8000/auth/login
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])

@app.get("/")
def read_root():
    return {"message": "System is running"}