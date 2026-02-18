from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

# 1. Load the password/user from .env
load_dotenv()

SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL")

# 2. Create the connection engine
engine = create_engine(SQLALCHEMY_DATABASE_URL)

# 3. Create a SessionLocal class (we use this to create a DB session for each request)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 4. Create the Base class (all your models will inherit from this)
Base = declarative_base()

# 5. Dependency (We use this later in API routes)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()