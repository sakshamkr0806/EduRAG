"""Upload route for chapter PDFs and optional diagram assets."""

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from config import settings
from services.pdf_processor import PDFValidationError
from services.rag_pipeline import WorkflowOrchestrationError, process_and_store_topic

router = APIRouter(tags=["Upload"])


@router.post("/upload", status_code=status.HTTP_200_OK)
async def upload_chapter(
    file: UploadFile = File(..., description="Chapter PDF file"),
    image_metadata: UploadFile | None = File(
        default=None, description="Optional image_metadata.json file"
    ),
    images: list[UploadFile] | None = File(
        default=None, description="Optional diagram image files"
    ),
):
    """Upload a chapter PDF (and optional diagrams) to process and index for RAG."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file must have a filename.",
        )

    pdf_bytes = await file.read()
    max_bytes = settings.MAX_PDF_SIZE_MB * 1024 * 1024
    if len(pdf_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"PDF file exceeds maximum allowed size of {settings.MAX_PDF_SIZE_MB} MB.",
        )

    metadata_bytes = await image_metadata.read() if image_metadata else None
    image_files: list[tuple[str, bytes]] = []
    if images:
        for img in images:
            if img.filename:
                image_files.append((img.filename, await img.read()))

    try:
        result = process_and_store_topic(
            pdf_bytes=pdf_bytes,
            filename=file.filename,
            image_metadata_bytes=metadata_bytes,
            image_files=image_files,
        )
        return result
    except PDFValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except WorkflowOrchestrationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process uploaded chapter: {exc}",
        ) from exc
