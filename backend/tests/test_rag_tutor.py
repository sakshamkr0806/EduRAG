"""Automated test suite for the EduRAG (FastAPI + n8n + Qdrant + Gemini) backend."""

from unittest.mock import patch
from uuid import uuid4
import fitz
import httpx
import pytest
from fastapi.testclient import TestClient

from config import settings
from data.sample.create_sample_pdf import build_sample_pdf
from main import app
from services.chunking import chunk_pages
from services.image_retrieval import (
    list_topic_images,
    prepare_topic_images_for_ingestion,
    validate_image_metadata,
)
from services.pdf_processor import ExtractedPage, PDFValidationError, validate_and_extract_pdf
from services.qdrant_service import (
    check_qdrant_health,
    ensure_all_collections,
    search_points,
    topic_exists_in_qdrant,
    upsert_points,
)

client = TestClient(app)


@pytest.fixture(scope="session")
def sample_pdf_bytes(tmp_path_factory) -> bytes:
    pdf_path = tmp_path_factory.mktemp("sample") / "sound_chapter.pdf"
    build_sample_pdf(pdf_path)
    return pdf_path.read_bytes()


def test_pdf_extraction_and_page_preservation(sample_pdf_bytes):
    pages, total_pages = validate_and_extract_pdf(sample_pdf_bytes, filename="sound_chapter.pdf")
    assert total_pages == 5
    assert len(pages) == 5
    assert pages[0].page_number == 1
    assert "vibrating" in pages[0].text.lower()
    assert pages[4].page_number == 5
    assert "cochlea" in pages[4].text.lower()


def test_invalid_pdf_handling():
    with pytest.raises(PDFValidationError):
        validate_and_extract_pdf(b"not a pdf", filename="notes.txt")

    with pytest.raises(PDFValidationError):
        validate_and_extract_pdf(b"not a pdf", filename="broken.pdf")

    empty_doc = fitz.open()
    empty_doc.new_page()
    empty_bytes = empty_doc.tobytes()
    empty_doc.close()
    with pytest.raises(PDFValidationError):
        validate_and_extract_pdf(empty_bytes, filename="blank.pdf")


def test_chunking_preserves_page_numbers():
    pages = [
        ExtractedPage(page_number=1, text="Sentence one. " * 60),
        ExtractedPage(page_number=2, text="Second page content. " * 60),
    ]
    chunks = chunk_pages(pages, topic_id="topic_test", chunk_size=500, overlap=100)
    assert len(chunks) >= 4
    assert len([c for c in chunks if c.page_number == 1]) >= 2
    assert len([c for c in chunks if c.page_number == 2]) >= 2
    assert all(c.topic_id == "topic_test" for c in chunks)
    assert chunks[0].chunk_id == "chunk_001"


def test_image_metadata_validation_and_preparation():
    with pytest.raises(ValueError):
        validate_image_metadata({"not": "a list"})

    with pytest.raises(ValueError):
        validate_image_metadata([{"id": "1", "title": "missing fields"}])

    prepared = prepare_topic_images_for_ingestion(
        topic_id="test_topic_imgs",
        metadata_json_bytes=None,
        image_files=[],
    )
    assert len(prepared) == 6
    assert all("point_id" in img and "text_for_embedding" in img for img in prepared)

    listed = list_topic_images("nonexistent_uses_default")
    assert len(listed) == 6


def test_qdrant_collections_and_cosine_search():
    """Verify Qdrant is healthy, collections exist, and cosine search preserves payloads."""
    if not check_qdrant_health():
        pytest.skip("Qdrant is not reachable on localhost:6333")

    ensure_all_collections()
    test_topic = f"pytest_topic_{uuid4().hex[:8]}"
    dim = settings.QDRANT_VECTOR_SIZE

    vec_bell = [1.0] + [0.0] * (dim - 1)
    vec_ear = [0.0, 1.0] + [0.0] * (dim - 2)
    chunk_id_1 = str(uuid4())
    chunk_id_2 = str(uuid4())
    img_id_1 = str(uuid4())

    try:
        upsert_points(
            settings.QDRANT_CHUNKS_COLLECTION,
            [
                {
                    "id": chunk_id_1,
                    "vector": vec_bell,
                    "payload": {
                        "chunk_id": "chunk_001",
                        "topic_id": test_topic,
                        "page_number": 1,
                        "text": "A vibrating bell produces sound.",
                    },
                },
                {
                    "id": chunk_id_2,
                    "vector": vec_ear,
                    "payload": {
                        "chunk_id": "chunk_002",
                        "topic_id": test_topic,
                        "page_number": 5,
                        "text": "The cochlea converts vibrations into nerve signals.",
                    },
                },
            ],
        )
        upsert_points(
            settings.QDRANT_IMAGES_COLLECTION,
            [
                {
                    "id": img_id_1,
                    "vector": vec_bell,
                    "payload": {
                        "id": "img_001",
                        "topic_id": test_topic,
                        "filename": "bell_vibration.svg",
                        "title": "Bell Vibration",
                        "description": "Vibrating bell diagram",
                        "url": "/static/images/default/bell_vibration.svg",
                    },
                }
            ],
        )

        assert topic_exists_in_qdrant(test_topic) is True

        chunk_hits = search_points(
            settings.QDRANT_CHUNKS_COLLECTION,
            query_vector=vec_bell,
            topic_id=test_topic,
            limit=1,
        )
        assert len(chunk_hits) == 1
        assert chunk_hits[0]["payload"]["page_number"] == 1
        assert chunk_hits[0]["payload"]["topic_id"] == test_topic

        img_hits = search_points(
            settings.QDRANT_IMAGES_COLLECTION,
            query_vector=vec_bell,
            topic_id=test_topic,
            limit=1,
            score_threshold=0.5,
        )
        assert len(img_hits) == 1
        assert img_hits[0]["payload"]["filename"] == "bell_vibration.svg"
    finally:
        # Clean up test points from Qdrant
        httpx.post(
            f"{settings.QDRANT_URL}/collections/{settings.QDRANT_CHUNKS_COLLECTION}/points/delete",
            json={"points": [chunk_id_1, chunk_id_2]},
            timeout=5.0,
        )
        httpx.post(
            f"{settings.QDRANT_URL}/collections/{settings.QDRANT_IMAGES_COLLECTION}/points/delete",
            json={"points": [img_id_1]},
            timeout=5.0,
        )


def test_fastapi_endpoints_with_n8n_orchestration(sample_pdf_bytes):
    health_res = client.get("/health")
    assert health_res.status_code == 200
    h = health_res.json()
    assert h["status"] == "ok"
    assert h["vector_db"] == "qdrant"
    assert h["orchestrator"] == "n8n"

    # Invalid PDF -> 400
    bad_res = client.post(
        "/upload",
        files={"file": ("bad.txt", b"hello world", "text/plain")},
    )
    assert bad_res.status_code == 400

    # Missing topicId -> 404
    missing_res = client.post(
        "/chat",
        json={"topicId": "nonexistent_topic_xyz", "question": "What is sound?"},
    )
    assert missing_res.status_code == 404

    # Mock n8n webhook + Gemini key for deterministic API contract verification
    with (
        patch.object(settings, "GEMINI_API_KEY", "test-key"),
        patch("services.rag_pipeline.ensure_all_collections"),
        patch(
            "services.rag_pipeline._post_n8n_webhook",
            return_value={"success": True, "images_indexed": 6},
        ) as mock_n8n,
    ):
        up_res = client.post(
            "/upload",
            files={"file": ("sound_chapter.pdf", sample_pdf_bytes, "application/pdf")},
        )
        assert up_res.status_code == 200
        up_data = up_res.json()
        assert up_data["success"] is True
        assert up_data["total_pages"] == 5
        assert up_data["total_chunks"] >= 5
        assert mock_n8n.called
        sent_payload = mock_n8n.call_args[0][1]
        assert "gemini_api_key" not in sent_payload
        assert len(sent_payload["chunks"]) == up_data["total_chunks"]
        assert len(sent_payload["images"]) == 6

    with (
        patch.object(settings, "GEMINI_API_KEY", "test-key"),
        patch("services.rag_pipeline.topic_exists", return_value=True),
        patch(
            "services.rag_pipeline._post_n8n_webhook",
            return_value={
                "success": True,
                "answer": "A vibrating bell produces sound waves (Page 1).",
                "sources": [{"page": 1, "chunk_id": "chunk_001", "similarity": 0.88}],
                "image": {
                    "id": "img_001",
                    "title": "Bell Vibration and Sound Production",
                    "filename": "bell_vibration.svg",
                    "description": "Diagram explaining how a vibrating bell produces sound.",
                    "url": "/static/images/default/bell_vibration.svg",
                    "similarity": 0.81,
                },
                "llm_mode": "gemini_n8n",
            },
        ),
    ):
        chat_res = client.post(
            "/chat",
            json={"topicId": "sound_chapter_test", "question": "How does a bell produce sound?"},
        )
        assert chat_res.status_code == 200
        chat_data = chat_res.json()
        assert chat_data["success"] is True
        assert chat_data["sources"][0]["page"] == 1
        assert chat_data["image"]["filename"] == "bell_vibration.svg"


def test_out_of_scope_and_low_relevance_suppresses_image():
    """Verify unrelated questions never return a diagram even if image score is high."""
    # Case 1: Refusal phrasing in answer -> image forced to None
    with (
        patch("services.rag_pipeline.topic_exists", return_value=True),
        patch(
            "services.rag_pipeline._post_n8n_webhook",
            return_value={
                "success": True,
                "answer": "The uploaded chapter does not contain information about photosynthesis in plants.",
                "sources": [{"page": 4, "chunk_id": "chunk_010", "similarity": 0.64}],
                "image": {
                    "id": "img_006",
                    "title": "Reflection of Sound and Echo",
                    "filename": "echo_reflection.svg",
                    "description": "Echo diagram",
                    "url": "/static/images/default/echo_reflection.svg",
                    "similarity": 0.74,
                },
                "llm_mode": "gemini_n8n",
            },
        ),
    ):
        res = client.post(
            "/chat",
            json={"topicId": "sound_chapter_test", "question": "Explain photosynthesis in plants."},
        )
        assert res.status_code == 200
        assert res.json()["image"] is None

    # Case 2: Low chunk similarity (< 0.60) -> image forced to None
    with (
        patch("services.rag_pipeline.topic_exists", return_value=True),
        patch(
            "services.rag_pipeline._post_n8n_webhook",
            return_value={
                "success": True,
                "answer": "Here is some general text.",
                "sources": [{"page": 1, "chunk_id": "chunk_001", "similarity": 0.5319}],
                "image": {
                    "id": "img_006",
                    "title": "Reflection of Sound and Echo",
                    "filename": "echo_reflection.svg",
                    "description": "Echo diagram",
                    "url": "/static/images/default/echo_reflection.svg",
                    "similarity": 0.74,
                },
                "llm_mode": "gemini_n8n",
            },
        ),
    ):
        res = client.post(
            "/chat",
            json={"topicId": "sound_chapter_test", "question": "Explain photosynthesis in plants."},
        )
        assert res.status_code == 200
        assert res.json()["image"] is None
