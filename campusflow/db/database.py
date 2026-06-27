from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db.models import Base
from config import DATABASE_URL

engine        = create_engine(DATABASE_URL, echo=False)
SessionLocal  = sessionmaker(bind=engine)


def init_db():
    """Creates all tables. Run once on startup."""
    Base.metadata.create_all(bind=engine)


def get_db_session():
    """Returns a new database session. Caller must close()."""
    return SessionLocal()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
