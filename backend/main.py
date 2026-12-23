"""FastAPI entrypoint for the RAG-Based AI Tutor backend."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import settings
from routes.chat import router as chat_router
from routes.upload import router as upload_router
from services.qdrant_service import check_qdrant_health

app = FastAPI(
    title="RAG-Based AI Tutor API",
    description="Educational AI Tutor orchestrated with FastAPI, n8n, Qdrant, and Gemini",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve stored diagrams (default and topic-specific)
app.mount("/static/images", StaticFiles(directory=str(settings.IMAGES_DIR)), name="images")

app.include_router(upload_router)
app.include_router(chat_router)


@app.get("/health", tags=["Health"])
async def health_check():
    """Return backend, Qdrant, n8n, and Gemini configuration status."""
    return {
        "status": "ok",
        "vector_db": "qdrant",
        "qdrant_url": settings.QDRANT_URL,
        "qdrant_healthy": check_qdrant_health(),
        "orchestrator": "n8n",
        "n8n_ingest_webhook": settings.N8N_INGEST_WEBHOOK_URL,
        "n8n_chat_webhook": settings.N8N_CHAT_WEBHOOK_URL,
        "embedding_model": settings.GEMINI_EMBEDDING_MODEL,
        "llm_provider": "gemini",
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "gemini_model": settings.GEMINI_MODEL,
    }
