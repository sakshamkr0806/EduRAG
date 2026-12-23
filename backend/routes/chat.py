"""Chat and image metadata routes."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from services.image_retrieval import list_topic_images
from services.rag_pipeline import (
    TopicNotFoundError,
    WorkflowOrchestrationError,
    answer_question,
    topic_exists,
)

router = APIRouter(tags=["Chat & Images"])


class ChatRequest(BaseModel):
    """Request payload for asking a question about an uploaded chapter."""

    topicId: str = Field(..., min_length=1, description="Unique topicId returned by /upload")
    question: str = Field(..., min_length=1, description="Student question")


@router.post("/chat", status_code=status.HTTP_200_OK)
async def chat_with_tutor(payload: ChatRequest):
    """Answer a student question using RAG and return the best matching diagram if relevant."""
    try:
        return answer_question(topic_id=payload.topicId.strip(), question=payload.question)
    except TopicNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except WorkflowOrchestrationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate answer: {exc}",
        ) from exc


@router.get("/images/{topicId}", status_code=status.HTTP_200_OK)
async def get_topic_images(topicId: str):
    """Return all image metadata associated with a topic."""
    if not topic_exists(topicId):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Topic '{topicId}' was not found.",
        )
    return {
        "success": True,
        "topicId": topicId,
        "images": list_topic_images(topicId),
    }
