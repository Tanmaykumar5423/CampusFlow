import os
from dotenv import load_dotenv

load_dotenv()

# Flask
FLASK_ENV  = os.getenv("FLASK_ENV", "development")
FLASK_PORT = int(os.getenv("FLASK_PORT", 5050))
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")

# Ollama / LLM
OLLAMA_BASE_URL   = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL      = os.getenv("OLLAMA_MODEL", "llama3")
OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))

# LLM Cloud Switching (Groq)
LLM_PROVIDER       = os.getenv("LLM_PROVIDER", "ollama")  # "ollama" | "groq"
GROQ_API_KEY       = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL          = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


# Database
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///campusflow.db")

# ChromaDB
CHROMA_PERSIST_DIR      = os.getenv("CHROMA_PERSIST_DIR", "./chroma_store")
CHROMA_COLLECTION_NAME  = os.getenv("CHROMA_COLLECTION_NAME", "campus_notices")

# Agent Safety
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "10"))
