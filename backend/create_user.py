from app.database.base import SessionLocal
from app.database.models import User, UserRole
from app.core.security import get_password_hash

db = SessionLocal()

# Check if user already exists
if not db.query(User).filter(User.email == "test@example.com").first():
    new_user = User(
        email="test@example.com",
        password_hash=get_password_hash("password123"),
        full_name="Test User",
        role=UserRole.TRAINEE
    )
    db.add(new_user)
    db.commit()
    print("User created successfully!")
else:
    print("User already exists.")

db.close()