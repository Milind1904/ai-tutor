from app.database.base import SessionLocal
from app.db.models import User
from app.core.security import get_password_hash

db = SessionLocal()

if not db.query(User).filter(User.email == "admin@example.com").first():
    new_admin = User(
        email="admin@example.com",
        password_hash=get_password_hash("admin123"),
        full_name="System Admin",
        role="admin",
    )
    db.add(new_admin)
    db.commit()
    print("Admin user created successfully!")
    print("  Email:    admin@example.com")
    print("  Password: admin123")
else:
    print("Admin user already exists.")

db.close()
