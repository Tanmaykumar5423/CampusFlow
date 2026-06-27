# CampusFlow

CampusFlow is an AI-powered campus assistant for discovering events, asking campus-related questions, and managing student event registrations.

This repository contains:

- `campusflow/` — Flask + LangGraph backend API and agent logic
- `campusflow-ui/` — Next.js frontend application

## Architecture Overview

- **Backend (`campusflow`)**
  - Flask API (`/api/chat`, `/api/registrations/<student_id>`, `/api/health`, `/api/admin/ingest`)
  - LangGraph-based agent that can query event data and assist students
  - SQLite + SQLAlchemy for persistence
  - Chroma vector store for retrieval use cases
- **Frontend (`campusflow-ui`)**
  - Next.js app for student chat and dashboard workflows
  - Uses `/api/*` routes proxied to the Flask backend (`http://localhost:5050`)

## Prerequisites

- Python 3.10+ (3.12 works)
- Node.js 18+ and npm
- (Optional) Ollama running locally at `http://localhost:11434` for local LLM usage
- (Optional) Groq API key for cloud LLM usage

## Backend Setup (`campusflow`)

```bash
cd /home/runner/work/CampusFlow/CampusFlow/campusflow
python -m pip install -r requirements.txt
python app.py
```

Backend runs on `http://localhost:5050` by default.

### Environment Variables

Create a `.env` file in `/home/runner/work/CampusFlow/CampusFlow/campusflow` if needed.

Common variables:

- `FLASK_PORT` (default: `5050`)
- `SECRET_KEY` (default: `dev-secret-change-me`)
- `LLM_PROVIDER` (`ollama` or `groq`, default: `ollama`)
- `OLLAMA_BASE_URL` (default: `http://localhost:11434`)
- `OLLAMA_MODEL` (default: `llama3`)
- `GROQ_API_KEY` (required when using `groq`)
- `GROQ_MODEL` (default: `openai/gpt-oss-20b`)
- `DATABASE_URL` (default: `sqlite:///campusflow.db`)

## Frontend Setup (`campusflow-ui`)

```bash
cd /home/runner/work/CampusFlow/CampusFlow/campusflow-ui
npm ci
npm run dev
```

Frontend runs on `http://localhost:3000`.

## Development Commands

### Backend

```bash
cd /home/runner/work/CampusFlow/CampusFlow/campusflow
python -m pytest -q
```

### Frontend

```bash
cd /home/runner/work/CampusFlow/CampusFlow/campusflow-ui
npm run lint
npm run build
```

## Notes

- Current frontend lint has pre-existing issues in `campusflow-ui/app/page.js`.
- Next.js production build succeeds with the current codebase.
