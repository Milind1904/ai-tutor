import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from pydantic import BaseModel

from app.db import models
from app.core import security
from app.database.base import get_db

router = APIRouter()

# --- 1. Pydantic Schemas ---

class UserRegisterSchema(BaseModel):
    email: str
    password: str

# --- 2. API Endpoints ---

@router.post("/login")
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(), 
    db: Session = Depends(get_db)
):
    # 1. Retrieve the user from the database
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    
    # 2. Check if user exists and password matches
    if not user or not security.verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 3. Create Access Token
    access_token_expires = timedelta(minutes=security.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = security.create_access_token(
        data={"sub": user.email, "role": user.role}, 
        expires_delta=access_token_expires
    )
    
    # 4. Return the token
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/register")
def register_user(
    user_in: UserRegisterSchema,
    db: Session = Depends(get_db)
):
    """
    Public endpoint to register a new user. 
    Automatically assigns the 'trainee' role.
    """
    # 1. Check if the email is already taken
    existing_user = db.query(models.User).filter(models.User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists."
        )

    # 2. Hash the password securely
    # Assuming your security file has a get_password_hash function!
    hashed_pwd = security.get_password_hash(user_in.password)

    # 3. Create the user object, hardcoding the role to 'trainee'
    new_user = models.User(
        id=uuid.uuid4(),
        email=user_in.email,
        password_hash=hashed_pwd,  
        role="trainee"            
    )

    # 4. Save to the database
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "User registered successfully",
        "user_id": str(new_user.id),
        "email": new_user.email,
        "role": new_user.role
    }