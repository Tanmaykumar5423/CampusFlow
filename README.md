# CampusFlow

CampusFlow is an AI-powered campus assistant for discovering events, asking campus-related questions, and managing student event registrations.

This repository contains:

- `campusflow/` — Flask + LangGraph backend API and agent logic
- `campusflow-ui/` — Next.js frontend application

## Architecture Overview

- **Backend (`campusflow`)**
  - Flask API for authentication, chat, registrations, health checks, and protected admin ingestion
  - LangGraph-based agent that can query event data and assist students
  - SQLite + SQLAlchemy for persistence
  - Chroma vector store for retrieval use cases
- **Frontend (`campusflow-ui`)**
  - Next.js app for student chat and dashboard workflows
  - Uses `/api/*` routes proxied to the Flask backend at `http://localhost:5050`

## Prerequisites

- Python 3.10+ (3.12 recommended)
- Node.js 18+ and npm
- (Optional) Ollama running locally at `http://localhost:11434`
- (Optional) Groq API key when using the Groq provider

## Backend Setup

```bash
cd campusflow
python -m pip install -r requirements.txt
cp .env.example .env
python app.py
```

Backend runs on `http://127.0.0.1:5050` by default.

### Environment Variables

| Variable | Purpose |
|---|---|
| `FLASK_ENV` | `development` or `production`; debug mode is enabled only in development |
| `FLASK_HOST` / `FLASK_PORT` | Bind address and port; defaults to `127.0.0.1:5050` |
| `SECRET_KEY` | Flask signing key; set a strong random value in production |
| `ADMIN_API_TOKEN` | Required to enable `POST /api/admin/ingest` |
| `REGISTRATION_INVITE_CODE` | Required for account signup in production |
| `CORS_ORIGINS` | Comma-separated allowed browser origins |
| `SESSION_MAX_AGE_SECONDS` | Session lifetime; defaults to 12 hours |
| `DATABASE_URL` | SQLAlchemy database URL; defaults to `sqlite:///campusflow.db` |
| `LLM_PROVIDER` | `ollama` or `groq` |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Ollama endpoint and model |
| `GROQ_API_KEY`, `GROQ_MODEL` | Groq credentials and model |

### Authentication and API Access

- Register with `POST /api/auth/register` using `name`, `email`, `student_id`, and `password`. In production, include `invite_code`.
- Sign in with `POST /api/auth/login`; the backend sets a signed, HttpOnly session cookie.
- Use `GET /api/auth/me` to validate the current session and `POST /api/auth/logout` to clear it.
- Chat and student registration endpoints require an authenticated session. The backend derives the student identity from that session; client-supplied student IDs are not trusted.
- `POST /api/admin/ingest` requires the `X-Admin-Token` header. Ingestion remains disabled if `ADMIN_API_TOKEN` is not configured.
- The former browser-only demo profiles and simulated Google sign-in have been removed. Create an account through the signup form.

**Deployment note:** the invite code is a bootstrap control, not proof of student identity. A real campus deployment should replace it with institution-managed SSO or an administrator-provisioned identity/verification flow.

## Frontend Setup

```bash
cd campusflow-ui
npm ci
npm run dev
```

Frontend runs on `http://localhost:3000`.

## Development Checks

Backend tests use a temporary SQLite database and do not write to the configured development database:

```bash
cd campusflow
python -m pytest -q
```

Frontend checks:

```bash
cd campusflow-ui
npm run lint
npm run build
```

## Database Upgrade Note

Startup creates newly introduced tables and adds a unique index for `(student_id, event_id)` on an existing registrations table. If old data contains duplicate student/event rows, startup stops with an actionable error; remove or reconcile those duplicates before restarting. Back up the database before deploying schema changes.

## Security Notes

- Never commit `.env` or production secrets.
- Set a unique, high-entropy `SECRET_KEY`, `ADMIN_API_TOKEN`, and `REGISTRATION_INVITE_CODE` in production.
- Restrict `CORS_ORIGINS` to the deployed frontend origin(s).
- Run production behind a production WSGI server and HTTPS; do not use Flask's development server.
