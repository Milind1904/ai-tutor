import sys
import os
sys.path.append(os.getcwd())

from app.database.base import SessionLocal
from app.db.models import User
from app.core.security import get_password_hash

def seed_database():
    db = SessionLocal()
    admin_user = db.query(User).filter(User.email == "admin@example.com").first()

    if not admin_user:
        print("👤 Creating admin user...")
        new_user = User(
            email="admin@example.com", 
            password_hash=get_password_hash("admin123"), # The correct column name!
            full_name="System Admin",
            role="admin"
        )
        db.add(new_user)
        db.commit()
        print("✅ User 'admin@example.com' created successfully!")
    else:
        print("✅ Admin already exists.")
        
    db.close()

if __name__ == "__main__":
    seed_database()