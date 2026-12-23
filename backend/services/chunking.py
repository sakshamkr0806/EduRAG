"""Page-preserving overlapping text chunking."""

from dataclasses import dataclass
from services.pdf_processor import ExtractedPage


@dataclass
class TextChunk:
    """A single text chunk with its topic and source page reference."""

    chunk_id: str
    topic_id: str
    page_number: int
    text: str


def _find_split_point(text: str, start: int, target_end: int) -> int:
    """Find a clean sentence or word boundary near target_end."""
    if target_end >= len(text):
        return len(text)

    # Prefer splitting at paragraph or sentence boundary in the last 30% of the window
    search_start = max(start + int((target_end - start) * 0.65), start + 1)
    window = text[search_start:target_end]

    for sep in ("\n\n", ". ", "? ", "! ", "\n"):
        pos = window.rfind(sep)
        if pos != -1:
            return search_start + pos + len(sep)

    # Fall back to whitespace boundary
    space_pos = window.rfind(" ")
    if space_pos != -1:
        return search_start + space_pos + 1

    return target_end


def chunk_pages(
    pages: list[ExtractedPage],
    topic_id: str,
    chunk_size: int = 650,
    overlap: int = 100,
) -> list[TextChunk]:
    """Split extracted pages into overlapping chunks while preserving page numbers.

    Chunking operates strictly within each page so that every chunk maps
    accurately to a single PDF page_number.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and < chunk_size.")

    chunks: list[TextChunk] = []
    chunk_counter = 1

    for page in pages:
        text = page.text.strip()
        if not text:
            continue

        if len(text) <= chunk_size:
            chunks.append(
                TextChunk(
                    chunk_id=f"chunk_{chunk_counter:03d}",
                    topic_id=topic_id,
                    page_number=page.page_number,
                    text=text,
                )
            )
            chunk_counter += 1
            continue

        start = 0
        text_len = len(text)
        while start < text_len:
            target_end = min(start + chunk_size, text_len)
            end = _find_split_point(text, start, target_end)
            segment = text[start:end].strip()

            if segment:
                chunks.append(
                    TextChunk(
                        chunk_id=f"chunk_{chunk_counter:03d}",
                        topic_id=topic_id,
                        page_number=page.page_number,
                        text=segment,
                    )
                )
                chunk_counter += 1

            if end >= text_len:
                break

            next_start = max(end - overlap, start + 1)
            # Snap next_start forward to a word boundary if mid-word
            if next_start > 0 and next_start < text_len and not text[next_start - 1].isspace():
                space_idx = text.find(" ", next_start)
                if space_idx != -1 and space_idx < end:
                    next_start = space_idx + 1
            start = next_start

    return chunks
