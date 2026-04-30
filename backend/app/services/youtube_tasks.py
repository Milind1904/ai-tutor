import os
import re
import logging
import tempfile
import traceback
from typing import Optional

logger = logging.getLogger(__name__)


MAX_DOWNLOAD_DURATION_SECONDS = 2 * 60 * 60  # 2 hours — beyond this, yt-dlp download is too slow/large


def _ytdlp_cookie_opts() -> dict:
    """Return yt-dlp cookie options based on env config. Empty dict if none configured."""
    from app.core.config import settings
    if settings.YOUTUBE_COOKIES_FILE:
        return {"cookiefile": settings.YOUTUBE_COOKIES_FILE}
    if settings.YOUTUBE_COOKIES_BROWSER:
        return {"cookiesfrombrowser": (settings.YOUTUBE_COOKIES_BROWSER,)}
    return {}


def _fetch_captions(video_id: str) -> Optional[str]:
    """Try youtube-transcript-api; return plain text or None."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
        # Priority: manual English → auto-generated English → any available language
        try:
            t = transcript_list.find_manually_created_transcript(["en"])
        except Exception:
            try:
                t = transcript_list.find_generated_transcript(["en"])
            except Exception:
                t = next(iter(transcript_list))
        data = t.fetch()
        return " ".join(entry["text"] for entry in data)
    except Exception as e:
        logger.info(f"Captions not available for {video_id}: {e}")
        return None


def _fetch_subtitles_via_ytdlp(video_id: str) -> Optional[str]:
    """Download auto-generated subtitles (VTT) via yt-dlp. No audio download."""
    try:
        import yt_dlp
        with tempfile.TemporaryDirectory() as tmpdir:
            ydl_opts = {
                "skip_download": True,
                "writeautomaticsub": True,
                "subtitleslangs": ["en", "en-US", "en-GB"],
                "subtitlesformat": "vtt",
                "outtmpl": os.path.join(tmpdir, "sub.%(ext)s"),
                "quiet": True,
                "no_warnings": True,
                **_ytdlp_cookie_opts(),
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([f"https://www.youtube.com/watch?v={video_id}"])

            vtt_files = [f for f in os.listdir(tmpdir) if f.endswith(".vtt")]
            if not vtt_files:
                logger.info(f"No VTT subtitle file found for {video_id}")
                return None

            with open(os.path.join(tmpdir, vtt_files[0]), "r", encoding="utf-8") as f:
                raw = f.read()

        # Strip WEBVTT header, timestamp lines, HTML tags; deduplicate overlapping cues
        text_lines = []
        prev = ""
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("WEBVTT") or line.startswith("NOTE"):
                continue
            if re.match(r"^\d{2}:\d{2}:\d{2}\.\d+\s*-->\s*", line):
                continue
            clean = re.sub(r"<[^>]+>", "", line).strip()
            if clean and clean != prev:
                text_lines.append(clean)
                prev = clean

        result = " ".join(text_lines)
        return result if result.strip() else None
    except Exception as e:
        logger.info(f"yt-dlp subtitle fallback failed for {video_id}: {e}")
        return None


def _get_video_duration(video_id: str) -> Optional[int]:
    """Fetch video duration in seconds via metadata only (no download)."""
    try:
        import yt_dlp
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, **_ytdlp_cookie_opts()}) as ydl:
            info = ydl.extract_info(
                f"https://www.youtube.com/watch?v={video_id}", download=False
            )
            return info.get("duration")
    except Exception:
        return None


def _download_and_transcribe(video_id: str) -> Optional[str]:
    """Download audio with yt-dlp and transcribe with Whisper."""
    duration = _get_video_duration(video_id)
    if duration and duration > MAX_DOWNLOAD_DURATION_SECONDS:
        logger.warning(
            f"{video_id} is {duration // 60}min — exceeds "
            f"{MAX_DOWNLOAD_DURATION_SECONDS // 60}min limit for yt-dlp fallback"
        )
        return None

    try:
        import yt_dlp
        from app.ai_engine.voice.stt import transcribe_audio_stream

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = os.path.join(tmpdir, "audio.%(ext)s")
            ydl_opts = {
                "format": "bestaudio/best",
                "outtmpl": out_path,
                "quiet": True,
                "no_warnings": True,
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "wav",
                }],
                **_ytdlp_cookie_opts(),
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([f"https://www.youtube.com/watch?v={video_id}"])

            wav_path = os.path.join(tmpdir, "audio.wav")
            if not os.path.exists(wav_path):
                logger.error(f"WAV file not found after yt-dlp download for {video_id}")
                return None

            with open(wav_path, "rb") as f:
                return transcribe_audio_stream(f)
    except Exception as e:
        logger.error(f"yt-dlp/Whisper fallback failed for {video_id}: {e}\n{traceback.format_exc()}")
        return None


def _mark_ready(db, youtube_session_id: str, chroma_key: str):
    from app.db.models import YouTubeSession
    row = db.query(YouTubeSession).filter(YouTubeSession.id == youtube_session_id).first()
    if row:
        row.status = "ready"
        row.transcript_text_id = chroma_key
        db.commit()


def _mark_failed(db, youtube_session_id: str):
    from app.db.models import YouTubeSession
    row = db.query(YouTubeSession).filter(YouTubeSession.id == youtube_session_id).first()
    if row:
        row.status = "failed"
        db.commit()


def process_youtube_for_ai(youtube_session_id: str, video_id: str):
    """
    Background task: fetch/transcribe YouTube video, embed into ChromaDB,
    update YouTubeSession status.
    """
    from app.database.base import SessionLocal
    from app.ai_engine.ingestion.embedder import chunk_transcript, store_embeddings

    db = SessionLocal()
    chroma_key = f"yt_{youtube_session_id}"

    try:
        logger.info(f"Starting YouTube ingestion for session {youtube_session_id} (video {video_id})")

        transcript_text = _fetch_captions(video_id)
        if not transcript_text:
            logger.info(f"Tier-1 (youtube-transcript-api) failed, trying yt-dlp subtitles for {video_id}")
            transcript_text = _fetch_subtitles_via_ytdlp(video_id)
        if not transcript_text:
            logger.info(f"Tier-2 (yt-dlp subtitles) failed, falling back to audio+Whisper for {video_id}")
            transcript_text = _download_and_transcribe(video_id)

        if not transcript_text or not transcript_text.strip():
            logger.error(f"No transcript obtained for {video_id}")
            _mark_failed(db, youtube_session_id)
            return

        # Pre-split into ~500-char word-boundary segments so chunk_transcript
        # (designed for many small Whisper segments) produces properly-sized chunks.
        words = transcript_text.split()
        segments: list[dict] = []
        current_words: list[str] = []
        current_len = 0
        fake_start = 0.0
        for word in words:
            current_words.append(word)
            current_len += len(word) + 1
            if current_len >= 500:
                segments.append({"text": " ".join(current_words), "start": fake_start, "end": fake_start + 30.0})
                fake_start += 30.0
                current_words = []
                current_len = 0
        if current_words:
            segments.append({"text": " ".join(current_words), "start": fake_start, "end": fake_start + 30.0})

        chunks = chunk_transcript(segments)

        if not chunks:
            logger.error(f"Chunking produced no output for {youtube_session_id}")
            _mark_failed(db, youtube_session_id)
            return

        store_embeddings(chunks, chroma_key)
        _mark_ready(db, youtube_session_id, chroma_key)
        logger.info(f"YouTube session {youtube_session_id} ready ({len(chunks)} chunks)")

    except Exception as e:
        logger.error(f"YouTube ingestion failed for {youtube_session_id}: {e}\n{traceback.format_exc()}")
        _mark_failed(db, youtube_session_id)
    finally:
        db.close()
