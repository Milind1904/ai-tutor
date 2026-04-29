import re
import base64
from app.ai_engine.voice.tts import text_to_speech_stream


def strip_markdown(text: str) -> str:
    """Remove markdown formatting so TTS speaks clean prose."""
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'\*{1,2}([^*]+)\*{1,2}', r'\1', text)
    text = re.sub(r'`([^`]+)`', r'\1', text)
    text = re.sub(r'^[-*+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\d+\.\s+', '', text, flags=re.MULTILINE)
    return text.strip()


async def tts_or_empty(sentence: str) -> str:
    """Generate TTS for a sentence and return base64, or '' on failure."""
    try:
        audio_bytes = await text_to_speech_stream(sentence)
        return base64.b64encode(audio_bytes).decode("utf-8") if audio_bytes else ""
    except Exception as tts_err:
        print(f"TTS Error: {tts_err}")
        return ""
