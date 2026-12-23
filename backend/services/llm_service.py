"""Isolated LLM service using Gemini API with extractive RAG fallback."""

from dataclasses import dataclass
from typing import Any
from google import genai
from google.genai import types
from config import settings

SYSTEM_PROMPT = """You are an educational AI tutor. Answer the student's question using only the provided context from the uploaded textbook.

Rules:
- Do not invent information.
- Do not use outside knowledge to fill missing information.
- Explain concepts in simple student-friendly language.
- Use examples when supported by the context.
- If the answer cannot be found in the provided context, clearly state that the uploaded chapter does not contain sufficient information.
- Include relevant PDF page references (e.g., Page 2).
- Distinguish uncertainty from confirmed information."""


@dataclass
class LLMResponse:
    """Result from the LLM or extractive fallback."""

    answer: str
    mode: str  # "gemini" or "extractive_fallback"
    notice: str | None = None


def _build_context_block(retrieved_chunks: list[tuple[dict[str, Any], float]]) -> str:
    """Format retrieved chunks with page numbers for grounded prompting."""
    sections = []
    for chunk, score in retrieved_chunks:
        sections.append(
            f"[Page {chunk['page_number']} | {chunk['chunk_id']} | relevance={score:.3f}]\n{chunk['text']}"
        )
    return "\n\n---\n\n".join(sections)


def _extractive_fallback(
    question: str,
    retrieved_chunks: list[tuple[dict[str, Any], float]],
    reason: str,
) -> LLMResponse:
    """Build a transparent, grounded extractive answer when the LLM is unavailable."""
    if not retrieved_chunks:
        return LLMResponse(
            answer=(
                f"{reason}\n\n"
                "No relevant passages were found in the uploaded chapter for this question."
            ),
            mode="extractive_fallback",
            notice=reason,
        )

    top_score = retrieved_chunks[0][1]
    if top_score < 0.25:
        return LLMResponse(
            answer=(
                f"{reason}\n\n"
                "The uploaded chapter does not contain sufficient information to answer "
                f'"{question}" (highest passage similarity: {top_score:.2f}).'
            ),
            mode="extractive_fallback",
            notice=reason,
        )

    lines = [
        f"{reason}",
        "",
        "Based on the most relevant passages from the uploaded chapter:",
        "",
    ]
    for chunk, score in retrieved_chunks[:3]:
        excerpt = chunk["text"].strip()
        if len(excerpt) > 360:
            excerpt = excerpt[:357].rsplit(" ", 1)[0] + "..."
        lines.append(f"- **Page {chunk['page_number']}** (similarity {score:.2f}): {excerpt}")

    return LLMResponse(
        answer="\n".join(lines),
        mode="extractive_fallback",
        notice=reason,
    )


def generate_grounded_answer(
    question: str,
    retrieved_chunks: list[tuple[dict[str, Any], float]],
) -> LLMResponse:
    """Generate a grounded answer using Gemini, or fall back to extractive RAG."""
    if not retrieved_chunks:
        return LLMResponse(
            answer="The uploaded chapter does not contain any indexed content to answer this question.",
            mode="extractive_fallback",
            notice="No chunks retrieved.",
        )

    if not settings.GEMINI_API_KEY:
        return _extractive_fallback(
            question,
            retrieved_chunks,
            reason=(
                "Note: GEMINI_API_KEY is not configured. Showing extractive RAG results directly "
                "from the uploaded textbook."
            ),
        )

    context_block = _build_context_block(retrieved_chunks)
    user_prompt = (
        f"Textbook Context:\n{context_block}\n\n"
        f"Student Question: {question}\n\n"
        "Answer using only the textbook context above and cite the relevant page numbers."
    )

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.2,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            return _extractive_fallback(
                question,
                retrieved_chunks,
                reason="Note: Gemini returned an empty response. Falling back to extractive RAG results.",
            )
        return LLMResponse(answer=text, mode="gemini")
    except Exception as exc:
        err_msg = str(exc)
        if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg.upper() or "RATE" in err_msg.upper():
            reason = (
                "Note: Gemini API rate limit reached. Falling back to extractive RAG results "
                "from the uploaded textbook."
            )
        else:
            reason = (
                f"Note: Gemini API request failed ({err_msg[:120]}). Falling back to extractive RAG "
                "results from the uploaded textbook."
            )
        return _extractive_fallback(question, retrieved_chunks, reason=reason)
