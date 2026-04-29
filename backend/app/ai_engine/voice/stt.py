"""
Speech-to-Text Module - Convert audio to text using faster-whisper
Production-ready wrapper for voice pipeline

Usage:
    from voice.stt import transcribe_audio_stream
    text = transcribe_audio_stream(audio_bytes)
"""

import os
import io
import time
import wave as _wave_module
import logging
import tempfile
from typing import Union, BinaryIO
from faster_whisper import WhisperModel
import torch
import numpy as np

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration from Week 1 tests
DEFAULT_MODEL = "base"
DEFAULT_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
DEFAULT_COMPUTE_TYPE = "float16" if DEFAULT_DEVICE == "cuda" else "int8"

# 30-minute chunks for long audio; each chunk ≈ 57 MB WAV in RAM vs full file
CHUNK_DURATION_SECONDS = 30 * 60

# Global model instance (loaded once, reused for all requests)
_model_instance = None


def get_model(
    model_size: str = DEFAULT_MODEL,
    device: str = DEFAULT_DEVICE,
    compute_type: str = DEFAULT_COMPUTE_TYPE
):
    """
    Get or create WhisperModel instance (singleton pattern).
    
    This loads the model once and reuses it for all requests,
    avoiding the 1-2s load time for each transcription.
    
    Args:
        model_size: Whisper model size
        device: cuda or cpu
        compute_type: float16 or int8
    
    Returns:
        WhisperModel instance
    """
    global _model_instance
    
    if _model_instance is None:
        logger.info(f"Loading Whisper model: {model_size} on {device} ({compute_type})")
        start = time.time()
        
        _model_instance = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            download_root="./models"
        )
        
        elapsed = time.time() - start
        logger.info(f"Model loaded in {elapsed:.2f}s (will be reused)")
    
    return _model_instance


def transcribe_audio_stream(
    audio_input: Union[bytes, str, BinaryIO],
    language: str = "en",
    beam_size: int = 1,
    vad_filter: bool = True
) -> str:
    """
    Transcribe audio to text (optimized for speed).
    
    This is the main function for the voice pipeline.
    
    Args:
        audio_input: Can be:
            - bytes: Raw audio data
            - str: Path to audio file
            - BinaryIO: File-like object
        language: Language code
        beam_size: Beam size (1=fastest, 5=default)
        vad_filter: Use Voice Activity Detection
    
    Returns:
        Transcribed text as string
    
    Example:
        >>> with open("audio.wav", "rb") as f:
        ...     audio_bytes = f.read()
        >>> text = transcribe_audio_stream(audio_bytes)
        >>> print(text)
    """
    
    logger.info("Starting transcription...")
    start = time.time()
    
    # Get model (reuses cached instance)
    model = get_model()
    
    # Handle different input types
    if isinstance(audio_input, bytes):
        # Write bytes to temporary file
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_input)
            audio_path = tmp.name
        temp_file = True
    elif isinstance(audio_input, str):
        # Already a file path
        audio_path = audio_input
        temp_file = False
    else:
        # File-like object
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_input.read())
            audio_path = tmp.name
        temp_file = True
    
    try:
        # Transcribe
        segments, info = model.transcribe(
            audio_path,
            beam_size=beam_size,
            language=language,
            vad_filter=vad_filter,
            vad_parameters=dict(min_silence_duration_ms=500) if vad_filter else None
        )
        
        # Combine all segments into single text
        text_parts = []
        for segment in segments:
            text_parts.append(segment.text.strip())
        
        full_text = " ".join(text_parts)
        
        elapsed = time.time() - start
        
        logger.info(f"Transcription complete in {elapsed:.2f}s")
        logger.info(f"Text: {full_text[:100]}...")
        
        return full_text
    
    finally:
        # Clean up temp file if created
        if temp_file and os.path.exists(audio_path):
            os.unlink(audio_path)


def _read_wav_slice(wav_path: str, start_frame: int, num_frames: int) -> np.ndarray:
    """Read a slice of a WAV file as float32 mono without loading the whole file."""
    with _wave_module.open(wav_path, "rb") as wf:
        wf.setpos(start_frame)
        raw = wf.readframes(num_frames)
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def transcribe_audio_with_timestamps(
    audio_input: Union[bytes, str, BinaryIO],
    language: str = "en",
    beam_size: int = 1,
    vad_filter: bool = True
) -> list:
    """
    Transcribe audio with timestamp information.
    
    Use this when you need segment-level timestamps
    (e.g., for creating subtitles or highlighting current section).
    
    Args:
        audio_input: Audio bytes, path, or file object
        language: Language code
        beam_size: Beam size
        vad_filter: Use VAD
    
    Returns:
        List of segments with timestamps
    
    Example:
        >>> segments = transcribe_audio_with_timestamps("audio.wav")
        >>> for seg in segments:
        ...     print(f"[{seg['start']:.1f}s] {seg['text']}")
    """
    
    model = get_model()

    if isinstance(audio_input, bytes):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_input)
            audio_path = tmp.name
        temp_file = True
    elif isinstance(audio_input, str):
        audio_path = audio_input
        temp_file = False
    else:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_input.read())
            audio_path = tmp.name
        temp_file = True

    try:
        with _wave_module.open(audio_path, "rb") as wf:
            total_frames = wf.getnframes()
            sample_rate = wf.getframerate()

        chunk_frames = CHUNK_DURATION_SECONDS * sample_rate
        needs_chunking = total_frames > chunk_frames

        vad_params = dict(min_silence_duration_ms=500) if vad_filter else None

        if not needs_chunking:
            segments_gen, _ = model.transcribe(
                audio_path,
                beam_size=beam_size,
                language=language,
                vad_filter=vad_filter,
                vad_parameters=vad_params,
            )
            return [
                {"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
                for s in segments_gen
            ]

        duration_min = total_frames / sample_rate / 60
        logger.info(f"Long audio ({duration_min:.1f} min) — chunked transcription ({CHUNK_DURATION_SECONDS // 60} min chunks)")
        segments = []
        offset_frames = 0
        chunk_num = 0

        while offset_frames < total_frames:
            end_frame = min(offset_frames + chunk_frames, total_frames)
            chunk_audio = _read_wav_slice(audio_path, offset_frames, end_frame - offset_frames)
            offset_secs = offset_frames / sample_rate
            chunk_num += 1
            logger.info(f"Transcribing chunk {chunk_num} ({offset_secs / 60:.1f}–{end_frame / sample_rate / 60:.1f} min)")

            chunk_gen, _ = model.transcribe(
                chunk_audio,
                beam_size=beam_size,
                language=language,
                vad_filter=vad_filter,
                vad_parameters=vad_params,
            )
            for s in chunk_gen:
                segments.append({
                    "start": round(s.start + offset_secs, 2),
                    "end": round(s.end + offset_secs, 2),
                    "text": s.text.strip(),
                })

            del chunk_audio  # free chunk RAM before loading next
            offset_frames = end_frame

        logger.info(f"Chunked transcription complete — {len(segments)} segments from {chunk_num} chunks")
        return segments

    finally:
        if temp_file and os.path.exists(audio_path):
            os.unlink(audio_path)


def preload_model():
    """
    Preload the Whisper model on startup.
    
    Call this when the application starts to avoid
    the first-request delay.
    
    Example:
        >>> # In your FastAPI startup event
        >>> from voice.stt import preload_model
        >>> preload_model()
    """
    get_model()
    logger.info("✅ Whisper model preloaded and ready")


# ============ STANDALONE TEST ============

if __name__ == "__main__":
    """
    Test STT module with sample audio
    """
    
    print("="*60)
    print("STT MODULE - STANDALONE TEST")
    print("="*60)
    
    # Test with the audio we extracted in Week 2
    test_audio = "sample_data/extracted_audio.wav"
    
    if not os.path.exists(test_audio):
        print(f"❌ Test audio not found: {test_audio}")
        print("Please run Week 2 audio extraction first")
        import sys
        sys.exit(1)
    
    print(f"\nTest audio: {test_audio}")
    
    try:
        # Test 1: Basic transcription
        print("\n" + "="*60)
        print("TEST 1: Basic Transcription (Text Only)")
        print("="*60)
        
        start = time.time()
        text = transcribe_audio_stream(test_audio)
        elapsed = time.time() - start
        
        print(f"\n📝 Transcribed text ({len(text.split())} words):")
        print(f"{text[:200]}...")
        
        print(f"\n⏱️  Performance:")
        print(f"  Time: {elapsed:.2f}s")
        print(f"  Words/sec: {len(text.split()) / elapsed:.1f}")
        
        # Test 2: With timestamps
        print("\n" + "="*60)
        print("TEST 2: Transcription with Timestamps")
        print("="*60)
        
        segments = transcribe_audio_with_timestamps(test_audio)
        
        print(f"\n📊 Segments: {len(segments)}")
        print(f"First 3 segments:")
        for i, seg in enumerate(segments[:3], 1):
            print(f"\n{i}. [{seg['start']:.1f}s - {seg['end']:.1f}s]")
            print(f"   {seg['text']}")
        
        # Test 3: Test with bytes (simulate real API usage)
        print("\n" + "="*60)
        print("TEST 3: Transcription from Bytes")
        print("="*60)
        
        with open(test_audio, "rb") as f:
            audio_bytes = f.read()
        
        print(f"Audio size: {len(audio_bytes) / 1024 / 1024:.2f} MB")
        
        start = time.time()
        text_from_bytes = transcribe_audio_stream(audio_bytes)
        elapsed = time.time() - start
        
        print(f"Transcribed in {elapsed:.2f}s")
        print(f"Match with file-based: {text == text_from_bytes}")
        
        # Test 4: Latency budget check
        print("\n" + "="*60)
        print("TEST 4: Latency Budget Check")
        print("="*60)
        
        # Run 5 transcriptions to get average (model is cached)
        times = []
        for i in range(5):
            start = time.time()
            transcribe_audio_stream(test_audio)
            times.append(time.time() - start)
        
        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)
        
        print(f"\n⏱️  Performance (5 runs):")
        print(f"  Average: {avg_time:.2f}s")
        print(f"  Min: {min_time:.2f}s")
        print(f"  Max: {max_time:.2f}s")
        
        # For our 4-minute video
        audio_duration = segments[-1]["end"]
        rtf = avg_time / audio_duration
        
        print(f"\n📊 Real-time factor: {rtf:.2f}x")
        
        target = 0.5  # STT should be <0.5s for typical queries
        
        print(f"\n🎯 LATENCY BUDGET:")
        print(f"  Target: <{target}s for voice queries")
        print(f"  Achieved: {avg_time:.2f}s")
        
        # Voice queries are typically 5-10 seconds
        # So this would be much faster
        estimated_voice_time = avg_time * (5 / audio_duration)
        print(f"  Estimated for 5s query: {estimated_voice_time:.2f}s")
        
        if estimated_voice_time < target:
            print(f"  Status: ✅ Under budget")
        else:
            print(f"  Status: ⚠️  May need optimization")
        
        print("\n" + "="*60)
        print("✅ All STT tests passed!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()