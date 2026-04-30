import os
import logging
from typing import List, Dict, Iterator
from groq import Groq
from app.core.config import settings
from app.ai_engine.ingestion.embedder import query_session
from app.ai_engine.prompts.interactive import build_interactive_prompt
from app.ai_engine.prompts.tutor import format_chat_history, format_context_with_timestamps

logger = logging.getLogger(__name__)


class InteractiveChain:
    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY not set!")
        self.client = Groq(api_key=settings.GROQ_API_KEY)

    def _retrieve(self, query: str, chroma_keys: List[str], n: int = 5) -> str:
        all_results = []
        for key in chroma_keys:
            try:
                all_results.extend(query_session(query, key, n_results=n))
            except Exception:
                pass
        all_results.sort(key=lambda r: r.get("distance", 1.0))
        return format_context_with_timestamps(all_results[:n])

    def generate_streaming(
        self,
        query: str,
        chroma_keys: List[str],
        chat_history: List[Dict[str, str]] = None,
    ) -> Iterator[str]:
        context = self._retrieve(query, chroma_keys)
        formatted_history = format_chat_history(chat_history or [])
        system_prompt = build_interactive_prompt(context, formatted_history)

        try:
            stream = self.client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query},
                ],
                temperature=0.5,
                max_tokens=600,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as e:
            logger.error(f"InteractiveChain streaming failed: {e}")
            yield f"Error: {str(e)}"
