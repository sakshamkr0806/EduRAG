"""Image metadata validation, local asset storage, and Qdrant metadata lookup."""

import json
import shutil
from pathlib import Path
from typing import Any
from uuid import uuid5, NAMESPACE_URL

from config import settings
from services.qdrant_service import list_topic_images_from_qdrant

REQUIRED_IMAGE_FIELDS = {"id", "filename", "title", "keywords", "description"}


def build_image_text(entry: dict[str, Any]) -> str:
    """Combine title, keywords, and description into a single searchable text."""
    title = str(entry.get("title", "")).strip()
    keywords = entry.get("keywords", [])
    if isinstance(keywords, list):
        kw_str = ", ".join(str(k).strip() for k in keywords if str(k).strip())
    else:
        kw_str = str(keywords).strip()
    description = str(entry.get("description", "")).strip()
    return f"{title}. Keywords: {kw_str}. {description}".strip()


def validate_image_metadata(entries: Any) -> list[dict[str, Any]]:
    """Validate a list of image metadata dicts."""
    if not isinstance(entries, list):
        raise ValueError("Image metadata JSON must be a list of diagram objects.")

    validated: list[dict[str, Any]] = []
    for idx, item in enumerate(entries):
        if not isinstance(item, dict):
            raise ValueError(f"Image metadata entry at index {idx} must be an object.")
        missing = REQUIRED_IMAGE_FIELDS - set(item.keys())
        if missing:
            raise ValueError(
                f"Image metadata entry at index {idx} is missing required fields: {sorted(missing)}"
            )
        keywords = item["keywords"]
        if not isinstance(keywords, list):
            keywords = [str(keywords)]
        validated.append(
            {
                "id": str(item["id"]).strip(),
                "filename": str(item["filename"]).strip(),
                "title": str(item["title"]).strip(),
                "keywords": [str(k).strip() for k in keywords if str(k).strip()],
                "description": str(item["description"]).strip(),
            }
        )
    return validated


def _get_topic_image_dir(topic_id: str) -> Path:
    """Return the image directory for a topic, falling back to default if none uploaded."""
    topic_dir = settings.IMAGES_DIR / topic_id
    if (topic_dir / "image_metadata.json").exists():
        return topic_dir
    return settings.DEFAULT_IMAGES_DIR


def prepare_topic_images_for_ingestion(
    topic_id: str,
    metadata_json_bytes: bytes | None,
    image_files: list[tuple[str, bytes]],
) -> list[dict[str, Any]]:
    """Save optional uploaded images to disk and return metadata payloads for n8n + Qdrant."""
    if metadata_json_bytes or image_files:
        topic_dir = settings.IMAGES_DIR / topic_id
        topic_dir.mkdir(parents=True, exist_ok=True)

        for fname, data in image_files:
            safe_name = Path(fname).name
            (topic_dir / safe_name).write_bytes(data)

        if metadata_json_bytes:
            try:
                parsed = json.loads(metadata_json_bytes.decode("utf-8"))
            except Exception as exc:
                shutil.rmtree(topic_dir, ignore_errors=True)
                raise ValueError(f"Invalid image metadata JSON: {exc}") from exc
            validated = validate_image_metadata(parsed)
        else:
            validated = []
            for idx, (fname, _) in enumerate(image_files, start=1):
                safe_name = Path(fname).name
                stem = Path(safe_name).stem.replace("_", " ").replace("-", " ").title()
                validated.append(
                    {
                        "id": f"img_{idx:03d}",
                        "filename": safe_name,
                        "title": stem,
                        "keywords": [w.lower() for w in stem.split()],
                        "description": f"Educational diagram illustrating {stem}.",
                    }
                )
        (topic_dir / "image_metadata.json").write_text(
            json.dumps(validated, indent=2), encoding="utf-8"
        )
    else:
        topic_dir = settings.DEFAULT_IMAGES_DIR
        metadata_path = topic_dir / "image_metadata.json"
        if not metadata_path.exists():
            return []
        validated = validate_image_metadata(json.loads(metadata_path.read_text(encoding="utf-8")))

    folder_name = topic_dir.name
    prepared: list[dict[str, Any]] = []
    for entry in validated:
        if not (topic_dir / entry["filename"]).is_file():
            continue
        point_id = str(uuid5(NAMESPACE_URL, f"{topic_id}:{entry['id']}"))
        prepared.append(
            {
                **entry,
                "point_id": point_id,
                "url": f"/static/images/{folder_name}/{entry['filename']}",
                "text_for_embedding": build_image_text(entry),
            }
        )
    return prepared


def list_topic_images(topic_id: str) -> list[dict[str, Any]]:
    """Return all image metadata associated with a topic from Qdrant (or local metadata fallback)."""
    qdrant_images = list_topic_images_from_qdrant(topic_id)
    if qdrant_images:
        return qdrant_images

    image_dir = _get_topic_image_dir(topic_id)
    metadata_path = image_dir / "image_metadata.json"
    if not metadata_path.exists():
        return []
    entries = validate_image_metadata(json.loads(metadata_path.read_text(encoding="utf-8")))
    folder_name = image_dir.name
    return [
        {
            **entry,
            "url": f"/static/images/{folder_name}/{entry['filename']}",
        }
        for entry in entries
        if (image_dir / entry["filename"]).is_file()
    ]
