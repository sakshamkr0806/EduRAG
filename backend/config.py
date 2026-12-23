"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root if present
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    """Central configuration for the RAG AI Tutor backend."""

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    GEMINI_EMBEDDING_MODEL: str = (
        os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()
        or "gemini-embedding-001"
    )

    # Qdrant configuration
    QDRANT_URL: str = os.getenv("QDRANT_URL", "http://localhost:6333").strip().rstrip("/")
    N8N_QDRANT_URL: str = (
        os.getenv("N8N_QDRANT_URL", "http://host.docker.internal:6333").strip().rstrip("/")
    )
    QDRANT_CHUNKS_COLLECTION: str = os.getenv("QDRANT_CHUNKS_COLLECTION", "edurag_chunks").strip()
    QDRANT_IMAGES_COLLECTION: str = os.getenv("QDRANT_IMAGES_COLLECTION", "edurag_images").strip()
    QDRANT_VECTOR_SIZE: int = int(os.getenv("QDRANT_VECTOR_SIZE", "3072"))

    # n8n Webhook URLs
    N8N_INGEST_WEBHOOK_URL: str = (
        os.getenv("N8N_INGEST_WEBHOOK_URL", "http://localhost:5678/webhook/edurag-ingest")
        .strip()
    )
    N8N_CHAT_WEBHOOK_URL: str = (
        os.getenv("N8N_CHAT_WEBHOOK_URL", "http://localhost:5678/webhook/edurag-chat")
        .strip()
    )

    CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "650"))
    CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "100"))
    TOP_K: int = int(os.getenv("TOP_K", "4"))
    IMAGE_SIMILARITY_THRESHOLD: float = float(os.getenv("IMAGE_SIMILARITY_THRESHOLD", "0.45"))
    MIN_CHUNK_SIMILARITY: float = float(os.getenv("MIN_CHUNK_SIMILARITY", "0.60"))

    BASE_DIR: Path = Path(__file__).resolve().parent
    DATA_DIR: Path = BASE_DIR / "data"
    IMAGES_DIR: Path = DATA_DIR / "images"
    DEFAULT_IMAGES_DIR: Path = IMAGES_DIR / "default"
    SAMPLE_DIR: Path = DATA_DIR / "sample"

    MAX_PDF_SIZE_MB: int = 25


settings = Settings()

# Ensure required directories exist
settings.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
settings.DEFAULT_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
settings.SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
