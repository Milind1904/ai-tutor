from app.database.base import engine, Base, SessionLocal
from app.db.models import User
from app.core.security import get_password_hash
from sqlalchemy import text # <-- We need this to run raw SQL

def init_postgres():
    print("💥 Initiating nuclear database wipe (CASCADE)...")
    
    # 1. Force Postgres to drop EVERYTHING, ignoring all constraints
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE;"))
        conn.execute(text("CREATE SCHEMA public;"))
        conn.execute(text("GRANT ALL ON SCHEMA public TO public;"))
        
    print("⚙️ Creating fresh, perfect PostgreSQL tables...")
    
    # 2. Build the new tables from our models
    Base.metadata.create_all(bind=engine)
    
    # 3. Insert the Admin User
    db = SessionLocal()
    admin_user = db.query(User).filter(User.email == "admin@example.com").first()
    
    if not admin_user:
        print("👤 Creating admin user...")
        hashed_pw = get_password_hash("admin123") 
        new_user = User(
            email="admin@example.com", 
            hashed_password=hashed_pw, 
            role="Admin"
        )
        db.add(new_user)
        db.commit()
        print("✅ User 'admin@example.com' created successfully in PostgreSQL!")
    else:
        print("✅ User 'admin@example.com' already exists.")
        
    db.close()

if __name__ == "__main__":
    init_postgres()