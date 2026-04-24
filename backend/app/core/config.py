import warnings

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/ai_tutor"
    SECRET_KEY: str = "changeme"
    GROQ_API_KEY: str = ""
    FRONTEND_URL: str = "http://localhost:5173"

    class Config:
        env_file = ".env"
        extra = "allow"


settings = Settings()

if settings.SECRET_KEY in ("changeme", "") or len(settings.SECRET_KEY) < 16:
    warnings.warn(
        "WARNING: SECRET_KEY is using an insecure default. Set a proper value in backend/.env for production.",
        stacklevel=2,
    )
