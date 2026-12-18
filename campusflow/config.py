import os
from dotenv import load_dotenv

load_dotenv()

# Flask
FLASK_ENV = os.getenv("FLASK_ENV", "development").lower()
FLASK_PORT = int(os.getenv("FLASK_PORT", 5050))
FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
ADMIN_API_TOKEN = os.getenv("ADMIN_API_TOKEN", "")
REGISTRATION_INVITE_CODE = os.getenv("REGISTRATION_INVITE_CODE", "")
SESSION_MAX_AGE_SECONDS = int(os.getenv("SESSION_MAX_AGE_SECONDS", "43200"))
RATE_LIMIT_STORAGE_URL = os.getenv("RATE_LIMIT_STORAGE_URL", "memory://")
MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(1024 * 1024)))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if origin.strip()
]

if FLASK_ENV == "production":
    if SECRET_KEY == "dev-secret-change-me" or len(SECRET_KEY) < 32:
        raise RuntimeError("SECRET_KEY must contain at least 32 characters in production.")
    if RATE_LIMIT_STORAGE_URL == "memory://":
        raise RuntimeError("Configure a shared RATE_LIMIT_STORAGE_URL (for example Redis) in production.")
    if not CORS_ORIGINS or any("localhost" in origin or "127.0.0.1" in origin for origin in CORS_ORIGINS):
        raise RuntimeError("Set CORS_ORIGINS to the deployed frontend origin(s) in production.")

# Ollama / LLM
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")
OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))

# LLM Cloud Switching (Groq)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

# Database
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///campusflow.db")

# ChromaDB
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_store")
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "campus_notices")

# Agent Safety
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "10"))
