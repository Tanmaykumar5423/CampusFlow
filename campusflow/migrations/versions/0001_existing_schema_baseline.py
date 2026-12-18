"""Create the pre-chat CampusFlow schema when it is not already present.

Existing installations are supported: tables already created by the previous
create_all-based startup are left intact, while the registration uniqueness
constraint is verified and added where safe.
"""
from alembic import op
import sqlalchemy as sa


revision = "0001_existing_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("student_id", sa.String(length=50), nullable=False, unique=True),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False, unique=True),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_users_student_id", "users", ["student_id"])
        op.create_index("ix_users_email", "users", ["email"])

    if "events" not in tables:
        op.create_table(
            "events",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text()),
            sa.Column("category", sa.String(length=50)),
            sa.Column("start_time", sa.DateTime(), nullable=False),
            sa.Column("end_time", sa.DateTime(), nullable=False),
            sa.Column("venue", sa.String(length=200)),
            sa.Column("organizer", sa.String(length=100)),
            sa.Column("max_capacity", sa.Integer(), server_default="100"),
            sa.Column("registered_count", sa.Integer(), server_default="0"),
            sa.Column("registration_open", sa.Boolean(), server_default=sa.true()),
            sa.Column("created_at", sa.DateTime()),
        )

    if "registrations" not in tables:
        op.create_table(
            "registrations",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("student_id", sa.String(length=50), nullable=False),
            sa.Column("event_id", sa.String(), sa.ForeignKey("events.id"), nullable=False),
            sa.Column("registered_at", sa.DateTime()),
            sa.Column("status", sa.String(length=20)),
            sa.UniqueConstraint("student_id", "event_id", name="uq_registration_student_event"),
        )

    if "email_digests" not in tables:
        op.create_table(
            "email_digests",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("sender", sa.String(length=200)),
            sa.Column("subject", sa.String(length=500)),
            sa.Column("body_text", sa.Text()),
            sa.Column("received_at", sa.DateTime()),
            sa.Column("category", sa.String(length=50)),
        )

    if "student_calendar" not in tables:
        op.create_table(
            "student_calendar",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("student_id", sa.String(length=50), nullable=False),
            sa.Column("title", sa.String(length=200)),
            sa.Column("start_time", sa.DateTime(), nullable=False),
            sa.Column("end_time", sa.DateTime(), nullable=False),
            sa.Column("event_type", sa.String(length=50)),
        )

    if "noticeboard_posts" not in tables:
        op.create_table(
            "noticeboard_posts",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("title", sa.String(length=300)),
            sa.Column("content", sa.Text()),
            sa.Column("category", sa.String(length=50)),
            sa.Column("posted_by", sa.String(length=100)),
            sa.Column("posted_at", sa.DateTime()),
            sa.Column("expires_at", sa.DateTime()),
        )

    inspector = sa.inspect(bind)
    if "registrations" in inspector.get_table_names():
        has_unique = any(
            item.get("column_names") == ["student_id", "event_id"]
            for item in inspector.get_unique_constraints("registrations")
        ) or any(
            item.get("unique") and item.get("column_names") == ["student_id", "event_id"]
            for item in inspector.get_indexes("registrations")
        )
        if not has_unique:
            duplicates = bind.execute(sa.text(
                "SELECT student_id, event_id FROM registrations "
                "GROUP BY student_id, event_id HAVING COUNT(*) > 1 LIMIT 1"
            )).first()
            if duplicates:
                raise RuntimeError(
                    "Duplicate student/event registrations must be reconciled "
                    "before the unique registration constraint can be applied."
                )
            op.create_index(
                "uq_registration_student_event",
                "registrations",
                ["student_id", "event_id"],
                unique=True,
            )


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table in ("noticeboard_posts", "student_calendar", "email_digests",
                  "registrations", "events", "users"):
        if table in inspector.get_table_names():
            op.drop_table(table)
