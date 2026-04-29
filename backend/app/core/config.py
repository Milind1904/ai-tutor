import warnings

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/ai_tutor"
    SECRET_KEY: str = "changeme"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    FRONTEND_URL: str = "http://localhost:5173"
    # YouTube bot detection bypass — set one of these in backend/.env
    # YOUTUBE_COOKIES_BROWSER=firefox  (or chrome, chromium, brave, edge)
    # YOUTUBE_COOKIES_FILE=/path/to/cookies.txt  (Netscape format)
    YOUTUBE_COOKIES_BROWSER: str = ""
    YOUTUBE_COOKIES_FILE: str = ""

    class Config:
        env_file = ".env"
        extra = "allow"


settings = Settings()

if settings.SECRET_KEY in ("changeme", "") or len(settings.SECRET_KEY) < 16:
    warnings.warn(
        "WARNING: SECRET_KEY is using an insecure default. Set a proper value in backend/.env for production.",
        stacklevel=2,
    )
