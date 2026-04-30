import os
import logging
from typing import Iterator, List
from groq import Groq
from app.core.config import settings
from app.ai_engine.ingestion.embedder import query_session
from app.ai_engine.prompts.lecture import build_lecture_prompt

logger = logging.getLogger(__name__)

BROAD_QUERIES = [
    "main concepts and key ideas",
    "examples and applications",
    "definitions and terminology",
    "processes and how things work",
]


def _retrieve_lecture_context(chroma_keys: List[str], n_per_key: int = 8) -> str:
    """Query each chroma_key and merge results into a single context string."""
    all_texts = []
    for key in chroma_keys:
        try:
            for broad_q in BROAD_QUERIES[:2]:
                results = query_session(broad_q, key, n_results=n_per_key // 2)
                all_texts.extend(r["text"] for r in results)
        except Exception as e:
            logger.warning(f"Could not query {key}: {e}")

    # Deduplicate while preserving order
    seen = set()
    unique_texts = []
    for t in all_texts:
        if t not in seen:
            seen.add(t)
            unique_texts.append(t)

    return "\n\n".join(unique_texts[:30])  # cap at 30 chunks to fit context


def stream_lecture_paragraphs(
    chroma_keys: List[str],
    target_duration_mins: int = 15,
    admin_instructions: str = "",
) -> Iterator[str]:
    """
    Yields complete paragraphs of lecture text, one at a time.
    Each yielded string is a paragraph ready for TTS.
    """
    context = _retrieve_lecture_context(chroma_keys)
    if not context:
        yield "I don't have any material to lecture on yet. Please make sure the course content has been processed and try again."
        return

    system_prompt = build_lecture_prompt(context, admin_instructions, target_duration_mins)

    if not settings.GROQ_API_KEY:
        yield "Lecture is unavailable because the Groq API key is not configured on the backend."
        return

    client = Groq(api_key=settings.GROQ_API_KEY)

    try:
        stream = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "Please begin the lecture now."},
            ],
            temperature=0.6,
            max_tokens=4096,
            stream=True,
        )

        buffer = ""
        for chunk in stream:
            delta = chunk.choices[0].delta.content or ""
            buffer += delta

            # Yield on double newline (paragraph break)
            while "\n\n" in buffer:
                para, buffer = buffer.split("\n\n", 1)
                para = para.strip()
                if para:
                    yield para

        # Yield any remaining text
        remaining = buffer.strip()
        if remaining:
            yield remaining

    except Exception as e:
        logger.error(f"Lecture generation failed: {e}")
        yield "I encountered an error generating the lecture. Please try again."
