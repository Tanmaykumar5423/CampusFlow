from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from config import DATABASE_URL
from db.models import Base


engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


def init_db():
    """Create missing tables and enforce registration uniqueness on existing DBs."""
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    if "registrations" not in inspector.get_table_names():
        return

    unique_indexes = inspector.get_indexes("registrations")
    has_unique_pair = any(
        index.get("unique")
        and index.get("column_names") == ["student_id", "event_id"]
        for index in unique_indexes
    )
    unique_constraints = inspector.get_unique_constraints("registrations")
    has_unique_constraint = any(
        constraint.get("column_names") == ["student_id", "event_id"]
        for constraint in unique_constraints
    )
    if has_unique_pair or has_unique_constraint:
        return

    try:
        with engine.begin() as connection:
            connection.execute(text(
                "CREATE UNIQUE INDEX uq_registration_student_event "
                "ON registrations (student_id, event_id)"
            ))
    except Exception as exc:
        raise RuntimeError(
            "Could not enforce unique student/event registrations. "
            "Resolve existing duplicate rows in registrations before restarting."
        ) from exc


def get_db_session():
    """Returns a new database session. Caller must close()."""
    return SessionLocal()


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
