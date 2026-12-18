# CampusFlow

CampusFlow is an AI-powered campus assistant for discovering university notices, email announcements and events, checking schedules, and managing student event registrations.

## Repository layout

- `campusflow/` — Flask API, LangGraph agent, SQLAlchemy persistence, ChromaDB retrieval and Alembic migrations.
- `campusflow-ui/` — Next.js frontend.

## Architecture

The browser talks to the Next.js app. Next.js rewrites `/api/*` requests to Flask. Flask authenticates the student, reads/writes their database records, and invokes the LangGraph agent when a chat message needs AI reasoning. Notices, email digests, events, schedules, registrations and chat history are served from the backend database; the frontend no longer uses seeded demo notices or browser-only chat history.

## Prerequisites

- Python 3.10+ (Python 3.11 recommended)
- Node.js 22+ and npm
- Optional: Ollama at `http://localhost:11434`, or a Groq API key
- Optional: Redis for shared rate-limit storage in multi-worker deployments

## Local development

### Backend

```bash
cd campusflow
python -m venv .venv
# Activate the environment, then:
python -m pip install -r requirements.txt
cp .env.example .env
python app.py
```

Flask listens on `http://127.0.0.1:5050` by default. Running `python app.py` applies Alembic migrations before starting Flask. For Gunicorn, apply migrations explicitly before starting workers.

### Frontend

```bash
cd campusflow-ui
npm ci
npm run dev
```

Next.js listens on `http://localhost:3000`. The Flask rewrite target defaults to `http://127.0.0.1:5050`; set `CAMPUSFLOW_API_URL` in `campusflow-ui/.env.local` when the backend runs at another origin (for example, another container or host).

## Backend configuration

See `campusflow/.env.example`. Important settings:

| Variable | Purpose |
|---|---|
| `FLASK_ENV` | `development`, `testing` or `production` |
| `SECRET_KEY` | Session signing secret; production requires at least 32 characters |
| `ADMIN_API_TOKEN` | Required by `POST /api/admin/ingest`; ingestion is disabled if missing |
| `REGISTRATION_INVITE_CODE` | Required for self-service signup in production |
| `CORS_ORIGINS` | Explicit allowed browser origins |
| `RATE_LIMIT_STORAGE_URL` | Limiter storage; production requires a shared store such as `redis://...` |
| `MAX_CONTENT_LENGTH` | Maximum request body size in bytes |
| `DATABASE_URL` | SQLAlchemy database URL |
| `LLM_PROVIDER` | `ollama` or `groq` |
| `CHROMA_PERSIST_DIR` | ChromaDB persistent store directory |

Production configuration intentionally fails fast if the session secret is weak, the rate limiter uses per-process memory storage, or CORS still permits localhost origins.

## Authentication and API

- `POST /api/auth/register` — create an account; production requires `invite_code`.
- `POST /api/auth/login` — verifies a password hash and sets a signed HttpOnly session cookie.
- `GET /api/auth/me` — returns the current authenticated profile.
- `POST /api/auth/logout` — clears the session cookie.
- `GET /api/notices`, `/api/emails`, `/api/events`, `/api/calendar` — authenticated live campus data.
- `POST /api/chat/sessions`, `GET /api/chat/sessions` — create/list the current student's conversations.
- `GET /api/chat/sessions/{id}/messages` — retrieve messages only when the session belongs to the authenticated student.
- `POST /api/chat` — sends a message to an owned session. Conversation history is read from the database; client-supplied history is not trusted.
- `GET /api/registrations/{student_id}` — returns only the authenticated student's registrations.
- `POST /api/admin/ingest` — requires the `X-Admin-Token` header.

The signup invite code is only a bootstrap restriction, not proof of campus identity. Before a real university rollout, integrate institutional SSO or an administrator-controlled identity-verification process. Google OAuth, password reset and email verification are not currently implemented.

## Database migrations

The app runs `alembic upgrade head` during startup through `db.database.init_db()`.

- New installations receive the full base schema and chat-history tables.
- Existing pre-Alembic databases are detected by the baseline migration; the migration leaves existing tables in place and adds the chat tables.
- The registration uniqueness constraint is verified. If legacy data contains duplicate `(student_id, event_id)` rows, startup stops with an actionable error. Reconcile those duplicates before retrying.
- Back up the database before deploying schema changes.
- To inspect migration state manually: `cd campusflow && alembic current`.
- To create a future migration: `alembic revision --autogenerate -m "describe schema change"`, inspect the generated file, then test both upgrade and downgrade paths.

## Tests and quality checks

Backend (uses an isolated temporary SQLite database through `tests/conftest.py`):

```bash
cd campusflow
python -m pytest -q
```

Frontend:

```bash
cd campusflow-ui
npm run lint
npm run build
```

GitHub Actions runs Python compilation, backend tests, frontend ESLint and a Next.js production build on pushes to feature/fix branches and pull requests targeting `main`.

## Production deployment

Do not use Flask's development server in production. Configure strong secrets, Redis-backed rate limiting, exact CORS origins, HTTPS and a production database. Example WSGI command:

```bash
cd campusflow
python -m db.database
gunicorn --workers 2 --bind 127.0.0.1:5050 app:app
```

Place a TLS-terminating reverse proxy in front of Gunicorn and configure `SESSION_COOKIE_SECURE` through `FLASK_ENV=production`. Set `CAMPUSFLOW_API_URL` to the backend's reachable internal origin in the frontend deployment. Set all secrets in the deployment platform, never commit `.env`.

## Current limitations

- The sample ingestion scripts still use repository-provided sample data; production data connectors and scheduled ingestion need to be configured separately.
- The calendar API exposes the student's stored calendar rows and event registrations. A full timetable import/integration is a separate integration.
- Self-service signup uses an invite code in production; institutional SSO and identity verification remain future work.
- Rate limiting uses Redis in production and in-memory storage only for local development/testing.
