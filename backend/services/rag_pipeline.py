"""RAG pipeline orchestrating FastAPI -> n8n workflows -> Qdrant + Gemini."""

from pathlib import Path
import re
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5
import httpx

from config import settings
from services.chunking import chunk_pages
from services.image_retrieval import prepare_topic_images_for_ingestion
from services.pdf_processor import validate_and_extract_pdf
from services.qdrant_service import ensure_all_collections, topic_exists_in_qdrant


class TopicNotFoundError(FileNotFoundError):
    """Raised when a requested topicId does not exist in Qdrant."""


class WorkflowOrchestrationError(RuntimeError):
    """Raised when an n8n workflow call fails or is unavailable."""


def _generate_topic_id(filename: str) -> str:
    """Generate a clean, unique topicId from the PDF filename."""
    stem = Path(filename).stem.lower()
    slug = re.sub(r"[^a-z0-9]+", "_", stem).strip("_")[:24] or "chapter"
    return f"{slug}_{uuid4().hex[:8]}"


def topic_exists(topic_id: str) -> bool:
    """Check whether topic_id has indexed chunks in Qdrant."""
    if not topic_id or not re.match(r"^[a-zA-Z0-9_-]+$", topic_id):
        return False
    return topic_exists_in_qdrant(topic_id)


def _post_n8n_webhook(url: str, payload: dict[str, Any], timeout: float = 120.0) -> dict[str, Any]:
    """Invoke an n8n webhook and return its JSON response."""
    try:
        res = httpx.post(url, json=payload, timeout=timeout)
    except httpx.RequestError as exc:
        raise WorkflowOrchestrationError(
            f"Cannot reach n8n workflow at {url}. Ensure n8n is running and the workflow is active. ({exc})"
        ) from exc

    if res.status_code == 404:
        raise WorkflowOrchestrationError(
            f"n8n webhook not found at {url}. Import and activate the workflow in n8n (http://localhost:5678)."
        )
    if res.status_code >= 400:
        detail = res.text[:300]
        raise WorkflowOrchestrationError(
            f"n8n workflow returned HTTP {res.status_code}: {detail}"
        )

    try:
        return res.json()
    except Exception as exc:
        raise WorkflowOrchestrationError(
            f"n8n workflow returned non-JSON response: {res.text[:200]}"
        ) from exc


def process_and_store_topic(
    pdf_bytes: bytes,
    filename: str,
    image_metadata_bytes: bytes | None = None,
    image_files: list[tuple[str, bytes]] | None = None,
) -> dict[str, Any]:
    """Extract PDF pages, chunk text, and trigger n8n PDF Ingestion workflow."""
    pages, total_pages = validate_and_extract_pdf(pdf_bytes, filename=filename)
    topic_id = _generate_topic_id(filename)

    chunks = chunk_pages(
        pages=pages,
        topic_id=topic_id,
        chunk_size=settings.CHUNK_SIZE,
        overlap=settings.CHUNK_OVERLAP,
    )

    prepared_chunks = [
        {
            "point_id": str(uuid5(NAMESPACE_URL, f"{topic_id}:{chunk.chunk_id}")),
            "chunk_id": chunk.chunk_id,
            "topic_id": chunk.topic_id,
            "page_number": chunk.page_number,
            "text": chunk.text,
        }
        for chunk in chunks
    ]

    prepared_images = prepare_topic_images_for_ingestion(
        topic_id=topic_id,
        metadata_json_bytes=image_metadata_bytes,
        image_files=image_files or [],
    )

    ensure_all_collections()

    payload = {
        "topicId": topic_id,
        "filename": Path(filename).name,
        "total_pages": total_pages,
        "total_chunks": len(prepared_chunks),
        "chunks": prepared_chunks,
        "images": prepared_images,
        "gemini_embedding_model": settings.GEMINI_EMBEDDING_MODEL,
        "qdrant_url": settings.N8N_QDRANT_URL,
    }

    n8n_result = _post_n8n_webhook(settings.N8N_INGEST_WEBHOOK_URL, payload)
    if not n8n_result.get("success", True):
        raise WorkflowOrchestrationError(f"n8n ingestion failed: {n8n_result}")

    return {
        "success": True,
        "topicId": topic_id,
        "filename": Path(filename).name,
        "total_chunks": len(prepared_chunks),
        "total_pages": total_pages,
    }


_OUT_OF_SCOPE_PHRASES = (
    "does not contain sufficient information",
    "does not contain information",
    "insufficient information",
    "no information about",
    "cannot be found in the provided",
    "not mentioned in the",
    "not covered in the",
    "does not provide information",
    "outside the scope",
)


def _is_out_of_scope_answer(answer: str) -> bool:
    """Return True when the generated answer indicates insufficient/missing chapter context."""
    lower = (answer or "").lower()
    return any(phrase in lower for phrase in _OUT_OF_SCOPE_PHRASES)


def _is_context_relevant(sources: list[dict[str, Any]]) -> bool:
    """Return True when at least one retrieved chunk meets the minimum chapter similarity."""
    if not sources:
        return False
    max_sim = max(float(s.get("similarity", 0.0)) for s in sources)
    return max_sim >= settings.MIN_CHUNK_SIMILARITY


def answer_question(topic_id: str, question: str) -> dict[str, Any]:
    """Validate topicId in Qdrant and trigger n8n Question Answering workflow."""
    clean_question = question.strip()
    if not clean_question:
        raise ValueError("Question cannot be empty.")

    if not topic_exists(topic_id):
        raise TopicNotFoundError(
            f"Topic '{topic_id}' was not found in Qdrant. Please upload a PDF first."
        )

    payload = {
        "topicId": topic_id,
        "question": clean_question,
        "top_k": settings.TOP_K,
        "image_threshold": settings.IMAGE_SIMILARITY_THRESHOLD,
        "min_chunk_similarity": settings.MIN_CHUNK_SIMILARITY,
        "gemini_model": settings.GEMINI_MODEL,
        "gemini_embedding_model": settings.GEMINI_EMBEDDING_MODEL,
        "qdrant_url": settings.N8N_QDRANT_URL,
    }

    result = _post_n8n_webhook(settings.N8N_CHAT_WEBHOOK_URL, payload)

    # Suppress any diagram if the answer is out-of-scope or retrieved chunks are weakly related
    if _is_out_of_scope_answer(result.get("answer", "")) or not _is_context_relevant(
        result.get("sources", [])
    ):
        result["image"] = None

    return result
