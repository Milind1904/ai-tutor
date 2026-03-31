from app.database.base import engine
from sqlalchemy import text

print("💥 Initiating database wipe...")
with engine.begin() as conn:
    conn.execute(text("DROP SCHEMA public CASCADE;"))
    conn.execute(text("CREATE SCHEMA public;"))
    conn.execute(text("GRANT ALL ON SCHEMA public TO public;"))
print("✅ Database is now a completely blank slate!")