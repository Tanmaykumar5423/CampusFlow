import os

from alembic import command
from alembic.config import Config

from config import DATABASE_URL


def init_db():
    """Apply versioned database migrations up to the latest revision."""
    project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    alembic_config = Config(os.path.join(project_dir, "alembic.ini"))
    alembic_config.set_main_option("script_location", os.path.join(project_dir, "migrations"))
    alembic_config.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))
    command.upgrade(alembic_config, "head")


def get_db_session():
    """Returns a new database session. Caller must close()."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from config import DATABASE_URL

    engine = create_engine(DATABASE_URL, echo=False)
    return sessionmaker(bind=engine)()


if __name__ == "__main__":
    init_db()
    print("Database migrations applied successfully.")
