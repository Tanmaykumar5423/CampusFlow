# CampusFlow Backend

The CampusFlow backend is a Flask API and LangGraph agent for campus notices, email digests, events, student schedules, registrations, and persistent AI conversations.

For the full product overview and deployment guide, see the [repository README](../README.md).

## Architecture

- Flask exposes authenticated JSON APIs under `/api`.
- SQLAlchemy stores students, events, notices, email digests, calendar entries, registrations, chat sessions, and messages.
- Alembic applies versioned database migrations at application startup.
- LangGraph coordinates the reasoning and campus-data tools.
- ChromaDB provides semantic noticeboard retrieval when the vector search tool is used.
- The Next.js frontend accesses the API through its `/api/*` rewrite.

## Local setup

```bash
python -m venv .venv
# Activate the environment.
python -m pip install -r requirements.txt
cp .env.example .env
python app.py
```

The API listens on `http://127.0.0.1:5050` by default. Configure the LLM provider in `.env`:

- `LLM_PROVIDER=ollama` with `OLLAMA_BASE_URL` and `OLLAMA_MODEL`, or
- `LLM_PROVIDER=groq` with `GROQ_API_KEY` and `GROQ_MODEL`.

See [`.env.example`](.env.example) for all supported settings.

## Authentication and API contract

- `POST /api/auth/register`: accepts `name`, `email`, `student_id`, and `password`; production also requires `invite_code`.
- `POST /api/auth/login`: verifies the stored password hash and issues a signed HttpOnly session cookie.
- `GET /api/auth/me`: returns the current authenticated student's profile.
- `POST /api/auth/logout`: clears the session cookie.
- `GET /api/notices`, `/api/emails`, `/api/events`, `/api/calendar`: authenticated dashboard data.
- `GET/POST /api/chat/sessions`: list or create the current student's chat sessions.
- `GET /api/chat/sessions/{session_id}/messages`: read messages only from a session owned by the current student.
- `POST /api/chat`: requires `message` and an owned `session_id`; the server loads prior conversation history from the database.
- `GET /api/registrations/{student_id}`: only the authenticated student's registrations are returned.
- `POST /api/admin/ingest`: requires the `X-Admin-Token` header and a configured `ADMIN_API_TOKEN`.

The API ignores any client-supplied student identity for authenticated operations. Student identity comes from the validated server session.

The production invite code is a bootstrap gate, not institutional identity verification. Google OAuth/SSO, email verification, and password reset are not implemented yet.

## Ingestion

Seed the bundled sample data manually during development:

```bash
python -m ingest.noticeboard_ingestor
python -m ingest.email_ingestor
```

Noticeboard and email dashboard endpoints read the SQL database. Noticeboard semantic search uses the ChromaDB collection. The admin ingestion API is protected and disabled when `ADMIN_API_TOKEN` is not configured.

## Database migrations

Running `python app.py` applies `alembic upgrade head` before starting Flask. When using Gunicorn, run `python -m db.database` as a one-off release step before starting workers.

- `0001_existing_schema` is a compatibility baseline: it creates missing legacy tables on a new database, preserves tables from older installations, and ensures registration uniqueness.
- `0002_chat_history` creates persistent chat session and message tables.
- Existing SQLite databases should be backed up before deployment.
- If duplicate `(student_id, event_id)` registrations exist, resolve them before starting; the migration deliberately fails rather than deleting data.
- Inspect state with `alembic current`.
- Generate future revisions with `alembic revision --autogenerate -m "describe change"`, then review and test the migration before deployment.

## Tests

Tests use a temporary SQLite file configured by `tests/conftest.py`, not the developer's configured database.

```bash
python -m pytest -q
```

The lightweight CI dependency set is in `requirements-ci.txt`. Full application/vector-search dependencies are in `requirements.txt`.

## Production

Use Gunicorn or another production WSGI server, HTTPS, a strong 32+ character `SECRET_KEY`, exact `CORS_ORIGINS`, `ADMIN_API_TOKEN`, `REGISTRATION_INVITE_CODE`, and a shared Redis-backed `RATE_LIMIT_STORAGE_URL`. Production startup rejects the development secret, localhost CORS origins, and in-memory rate-limit storage.

Example:

```bash
python -m db.database
gunicorn --workers 2 --bind 127.0.0.1:5050 app:app
```

Never commit `.env` or production secrets.
