from app.database.base import SessionLocal
from app.database.models import User, UserRole
from app.core.security import get_password_hash

db = SessionLocal()

# Check if admin already exists
if not db.query(User).filter(User.email == "admin@example.com").first():
    new_admin = User(
        email="admin@example.com",
        password_hash=get_password_hash("admin123"),
        full_name="System Admin",
        role=UserRole.ADMIN  # <--- Notice the Admin role here
    )
    db.add(new_admin)
    db.commit()
    print("Admin user created successfully!")
else:
    print("Admin user already exists.")

db.close()