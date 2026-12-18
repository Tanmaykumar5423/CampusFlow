from db.database import engine, init_db


def test_database_migrations_are_repeatable():
    init_db()
    init_db()


def test_latest_migration_revision_is_applied():
    with engine.connect() as connection:
        version = connection.exec_driver_sql(
            "SELECT version_num FROM alembic_version"
        ).scalar_one()
    assert version == "0002_chat_history"
