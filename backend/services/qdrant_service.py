"""Qdrant REST client helpers for collection management, topic checks, and vector search."""

from typing import Any
import httpx
from config import settings


def _qdrant_headers() -> dict[str, str]:
    return {"Content-Type": "application/json"}


def check_qdrant_health() -> bool:
    """Return True if Qdrant is reachable and healthy."""
    try:
        res = httpx.get(f"{settings.QDRANT_URL}/healthz", timeout=3.0)
        return res.status_code == 200
    except Exception:
        return False


def ensure_collection(collection_name: str, vector_size: int | None = None) -> None:
    """Create a Qdrant collection with Cosine distance if it does not already exist."""
    size = vector_size or settings.QDRANT_VECTOR_SIZE
    url = f"{settings.QDRANT_URL}/collections/{collection_name}"

    res = httpx.get(url, timeout=5.0)
    if res.status_code == 200:
        return

    create_res = httpx.put(
        url,
        headers=_qdrant_headers(),
        json={
            "vectors": {
                "size": size,
                "distance": "Cosine",
            }
        },
        timeout=10.0,
    )
    create_res.raise_for_status()


def ensure_all_collections(vector_size: int | None = None) -> None:
    """Ensure both document chunk and image collections exist in Qdrant."""
    ensure_collection(settings.QDRANT_CHUNKS_COLLECTION, vector_size=vector_size)
    ensure_collection(settings.QDRANT_IMAGES_COLLECTION, vector_size=vector_size)


def topic_exists_in_qdrant(topic_id: str) -> bool:
    """Check whether at least one chunk for topic_id exists in Qdrant."""
    try:
        res = httpx.post(
            f"{settings.QDRANT_URL}/collections/{settings.QDRANT_CHUNKS_COLLECTION}/points/scroll",
            headers=_qdrant_headers(),
            json={
                "filter": {
                    "must": [{"key": "topic_id", "match": {"value": topic_id}}]
                },
                "limit": 1,
                "with_payload": False,
                "with_vector": False,
            },
            timeout=5.0,
        )
        if res.status_code != 200:
            return False
        points = res.json().get("result", {}).get("points", [])
        return len(points) > 0
    except Exception:
        return False


def upsert_points(collection_name: str, points: list[dict[str, Any]]) -> None:
    """Upsert points into a Qdrant collection."""
    if not points:
        return
    res = httpx.put(
        f"{settings.QDRANT_URL}/collections/{collection_name}/points?wait=true",
        headers=_qdrant_headers(),
        json={"points": points},
        timeout=30.0,
    )
    res.raise_for_status()


def search_points(
    collection_name: str,
    query_vector: list[float],
    topic_id: str,
    limit: int = 4,
    score_threshold: float | None = None,
) -> list[dict[str, Any]]:
    """Run Qdrant Cosine similarity search filtered by topic_id."""
    body: dict[str, Any] = {
        "vector": query_vector,
        "filter": {"must": [{"key": "topic_id", "match": {"value": topic_id}}]},
        "limit": limit,
        "with_payload": True,
    }
    if score_threshold is not None:
        body["score_threshold"] = score_threshold

    res = httpx.post(
        f"{settings.QDRANT_URL}/collections/{collection_name}/points/search",
        headers=_qdrant_headers(),
        json=body,
        timeout=10.0,
    )
    res.raise_for_status()
    return res.json().get("result", [])


def list_topic_images_from_qdrant(topic_id: str) -> list[dict[str, Any]]:
    """Scroll image metadata payloads stored in Qdrant for a given topic_id."""
    res = httpx.post(
        f"{settings.QDRANT_URL}/collections/{settings.QDRANT_IMAGES_COLLECTION}/points/scroll",
        headers=_qdrant_headers(),
        json={
            "filter": {"must": [{"key": "topic_id", "match": {"value": topic_id}}]},
            "limit": 50,
            "with_payload": True,
            "with_vector": False,
        },
        timeout=5.0,
    )
    if res.status_code != 200:
        return []
    points = res.json().get("result", {}).get("points", [])
    return [p.get("payload", {}) for p in points if p.get("payload")]
