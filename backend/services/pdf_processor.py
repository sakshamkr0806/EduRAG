"""PDF validation and page-by-page text extraction using PyMuPDF."""

import re
from dataclasses import dataclass
import fitz  # PyMuPDF


class PDFValidationError(ValueError):
    """Raised when an uploaded file is not a valid or readable PDF."""


@dataclass
class ExtractedPage:
    """Represents cleaned text extracted from a single PDF page."""

    page_number: int
    text: str


def clean_extracted_text(raw_text: str) -> str:
    """Normalize whitespace and formatting while preserving paragraph breaks."""
    if not raw_text:
        return ""

    # Normalize line endings
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Remove soft hyphens or zero-width characters
    text = text.replace("\u00ad", "").replace("\u200b", "")
    # Collapse spaces/tabs on each line
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    # Collapse 3+ consecutive newlines into double newline (paragraph break)
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
    return cleaned.strip()


def validate_and_extract_pdf(file_bytes: bytes, filename: str = "") -> tuple[list[ExtractedPage], int]:
    """Validate PDF bytes and extract cleaned text page by page.

    Returns:
        A tuple of (list of non-empty ExtractedPage objects, total_pages in PDF).
    """
    if filename and not filename.lower().endswith(".pdf"):
        raise PDFValidationError("Invalid file type. Only .pdf files are supported.")

    if not file_bytes or len(file_bytes) < 5 or not file_bytes.lstrip().startswith(b"%PDF-"):
        raise PDFValidationError("Invalid PDF file. Missing PDF header.")

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFValidationError(f"Could not open PDF file: {exc}") from exc

    try:
        total_pages = len(doc)
        if total_pages == 0:
            raise PDFValidationError("The uploaded PDF contains no pages.")

        pages: list[ExtractedPage] = []
        for idx in range(total_pages):
            page = doc[idx]
            raw_text = page.get_text("text") or ""
            cleaned = clean_extracted_text(raw_text)
            if cleaned:
                pages.append(ExtractedPage(page_number=idx + 1, text=cleaned))

        if not pages:
            raise PDFValidationError(
                "No extractable text found in the PDF. Scanned image-only PDFs are not supported without OCR."
            )

        return pages, total_pages
    finally:
        doc.close()
