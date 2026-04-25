"""
Transcriber - Convert audio to timestamped text using faster-whisper
Part of the ingestion pipeline: Video → Audio → Transcript → Embeddings

Usage:
    from ingestion.transcriber import transcribe_audio
    segments = transcribe_audio("audio.wav")
"""

import os
import time
import json
import logging
from typing import List, Dict, Any, Optional
from faster_whisper import WhisperModel
import torch

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Model configuration from Week 1 tests
DEFAULT_MODEL = "base"  # Good balance of speed/accuracy
DEFAULT_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
DEFAULT_COMPUTE_TYPE = "float16" if DEFAULT_DEVICE == "cuda" else "int8"


def transcribe_audio(
    audio_path: str,
    model_size: str = DEFAULT_MODEL,
    device: str = DEFAULT_DEVICE,
    compute_type: str = DEFAULT_COMPUTE_TYPE,
    language: str = "en",
    beam_size: int = 1,
    vad_filter: bool = True,
    word_timestamps: bool = False
) -> List[Dict[str, Any]]:
    """
    Transcribe audio file to timestamped text segments.
    
    Args:
        audio_path: Path to audio file (.wav, .mp3, .m4a, etc.)
        model_size: Whisper model size (tiny, base, small, medium, large-v3)
        device: Device to use (cuda, cpu)
        compute_type: Computation type (float16, int8)
        language: Language code (en, es, fr, etc.) or None for auto-detection
        beam_size: Beam size for decoding (1=fastest, 5=default, higher=more accurate)
        vad_filter: Enable Voice Activity Detection to skip silence
        word_timestamps: Include word-level timestamps (slower)
    
    Returns:
        List of segment dictionaries with format:
        [
            {
                "start": 0.0,
                "end": 5.2,
                "text": "Welcome to this lecture on machine learning.",
                "words": [...] (if word_timestamps=True)
            },
            ...
        ]
    
    Raises:
        FileNotFoundError: If audio file doesn't exist
        RuntimeError: If transcription fails
    
    Example:
        >>> segments = transcribe_audio("lecture.wav")
        >>> for seg in segments:
        ...     print(f"[{seg['start']:.1f}s] {seg['text']}")
    """
    
    # Validate input
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    
    logger.info(f"Transcribing: {audio_path}")
    logger.info(f"Model: {model_size} on {device} ({compute_type})")
    
    try:
        # Reuse the preloaded singleton to avoid loading a second model on GPU
        logger.info("Loading Whisper model...")
        start_load = time.time()

        try:
            from app.ai_engine.voice.stt import get_model
            model = get_model(model_size, device, compute_type)
        except Exception:
            model = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
                download_root="./models"
            )

        load_time = time.time() - start_load
        logger.info(f"Model loaded in {load_time:.2f}s")
        
        # Transcribe
        logger.info("Starting transcription...")
        start_transcribe = time.time()
        
        segments_generator, info = model.transcribe(
            audio_path,
            beam_size=beam_size,
            language=language,
            vad_filter=vad_filter,
            vad_parameters=dict(min_silence_duration_ms=500) if vad_filter else None,
            word_timestamps=word_timestamps
        )
        
        # Convert generator to list
        transcript_segments = []
        
        for segment in segments_generator:
            seg_dict = {
                "start": round(segment.start, 2),
                "end": round(segment.end, 2),
                "text": segment.text.strip()
            }
            
            # Add word-level timestamps if requested
            if word_timestamps and hasattr(segment, 'words'):
                seg_dict["words"] = [
                    {
                        "word": w.word,
                        "start": round(w.start, 2),
                        "end": round(w.end, 2),
                        "probability": round(w.probability, 3)
                    }
                    for w in segment.words
                ]
            
            transcript_segments.append(seg_dict)
        
        transcribe_time = time.time() - start_transcribe
        
        # Log results
        total_duration = transcript_segments[-1]["end"] if transcript_segments else 0
        rtf = transcribe_time / total_duration if total_duration > 0 else 0
        
        logger.info(f"✅ Transcription complete")
        logger.info(f"Segments: {len(transcript_segments)}")
        logger.info(f"Duration: {total_duration:.2f}s")
        logger.info(f"Time taken: {transcribe_time:.2f}s")
        logger.info(f"Real-time factor: {rtf:.2f}x")
        logger.info(f"Language: {info.language} ({info.language_probability*100:.1f}% confidence)")
        
        return transcript_segments
    
    except Exception as e:
        raise RuntimeError(f"Transcription failed: {e}")


def save_transcript(
    segments: List[Dict[str, Any]],
    output_path: str,
    format: str = "json"
) -> str:
    """
    Save transcript to file.
    
    Args:
        segments: List of segment dictionaries from transcribe_audio()
        output_path: Path to save transcript
        format: Output format (json, txt, srt)
    
    Returns:
        Path to saved file
    
    Example:
        >>> segments = transcribe_audio("audio.wav")
        >>> save_transcript(segments, "transcript.json")
    """
    
    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
    
    if format == "json":
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(segments, f, indent=2, ensure_ascii=False)
    
    elif format == "txt":
        with open(output_path, "w", encoding="utf-8") as f:
            for seg in segments:
                f.write(f"[{seg['start']:.1f}s - {seg['end']:.1f}s] {seg['text']}\n")
    
    elif format == "srt":
        # SRT subtitle format
        with open(output_path, "w", encoding="utf-8") as f:
            for i, seg in enumerate(segments, 1):
                start_time = format_srt_time(seg['start'])
                end_time = format_srt_time(seg['end'])
                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{seg['text']}\n\n")
    
    else:
        raise ValueError(f"Unsupported format: {format}. Use 'json', 'txt', or 'srt'")
    
    logger.info(f"Transcript saved to: {output_path}")
    return output_path


def format_srt_time(seconds: float) -> str:
    """Format seconds as SRT timestamp (HH:MM:SS,mmm)"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def get_transcript_text(segments: List[Dict[str, Any]]) -> str:
    """
    Extract plain text from segments (useful for downstream processing).
    
    Args:
        segments: List of segment dictionaries
    
    Returns:
        Concatenated transcript text
    
    Example:
        >>> text = get_transcript_text(segments)
        >>> print(f"Total words: {len(text.split())}")
    """
    return " ".join(seg["text"] for seg in segments)


def get_transcript_stats(segments: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Get statistics about the transcript.
    
    Args:
        segments: List of segment dictionaries
    
    Returns:
        Dictionary with statistics
    """
    
    if not segments:
        return {
            "segment_count": 0,
            "total_duration": 0,
            "word_count": 0,
            "avg_segment_length": 0,
            "words_per_minute": 0
        }
    
    total_text = get_transcript_text(segments)
    word_count = len(total_text.split())
    total_duration = segments[-1]["end"]
    
    return {
        "segment_count": len(segments),
        "total_duration": round(total_duration, 2),
        "word_count": word_count,
        "avg_segment_length": round(total_duration / len(segments), 2),
        "words_per_minute": round((word_count / total_duration) * 60, 1) if total_duration > 0 else 0
    }


# ============ STANDALONE TEST ============

if __name__ == "__main__":
    """
    Test transcription with the extracted audio from Day 6-7
    """
    import sys
    
    test_audio = "sample_data/extracted_audio.wav"
    output_json = "sample_data/transcript.json"
    output_txt = "sample_data/transcript.txt"
    
    print("="*60)
    print("TRANSCRIBER - STANDALONE TEST")
    print("="*60)
    
    if not os.path.exists(test_audio):
        print(f"❌ Audio file not found: {test_audio}")
        print("Please run audio_loader.py first")
        sys.exit(1)
    
    try:
        # Transcribe
        print(f"\n🎤 Transcribing: {test_audio}\n")
        
        segments = transcribe_audio(test_audio)
        
        # Get stats
        print("\n" + "="*60)
        print("TRANSCRIPT STATISTICS")
        print("="*60)
        
        stats = get_transcript_stats(segments)
        
        print(f"\n📊 Stats:")
        print(f"  Segments: {stats['segment_count']}")
        print(f"  Duration: {stats['total_duration']}s")
        print(f"  Words: {stats['word_count']}")
        print(f"  Avg segment: {stats['avg_segment_length']}s")
        print(f"  Speaking rate: {stats['words_per_minute']} words/min")
        
        # Save in multiple formats
        print("\n" + "="*60)
        print("SAVING TRANSCRIPT")
        print("="*60)
        
        save_transcript(segments, output_json, format="json")
        save_transcript(segments, output_txt, format="txt")
        
        # Show first 5 segments
        print("\n📝 First 5 segments:")
        for i, seg in enumerate(segments[:5], 1):
            print(f"\n{i}. [{seg['start']:.1f}s - {seg['end']:.1f}s]")
            print(f"   {seg['text']}")
        
        if len(segments) > 5:
            print(f"\n... and {len(segments) - 5} more segments")
        
        print("\n" + "="*60)
        print("✅ Transcription successful!")
        print("="*60)
        print(f"\nFiles created:")
        print(f"  - {output_json} (JSON format)")
        print(f"  - {output_txt} (Human-readable)")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)