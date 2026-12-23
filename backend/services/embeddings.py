"""Gemini embedding helper (used when FastAPI needs direct embedding, e.g. health/utils)."""

from google import genai
from config import settings


def generate_gemini_embedding(text: str) -> list[float]:
    """Generate an embedding vector using Google Gemini's embedding API."""
    if not settings.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not configured.")
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    response = client.models.embed_content(
        model=settings.GEMINI_EMBEDDING_MODEL,
        contents=text,
    )
    return list(response.embeddings[0].values)
