from sqlalchemy import text

from app.db.session import SessionLocal


def check_connection() -> None:
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        print("Database connection successful.")
    finally:
        db.close()


if __name__ == "__main__":
    check_connection()
