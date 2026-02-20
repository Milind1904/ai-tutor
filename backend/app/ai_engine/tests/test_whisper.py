"""
Day 2: Whisper Proof-of-Concept Test
Tests faster-whisper transcription with performance metrics.

Usage: python backend/app/ai_engine/tests/test_whisper.py
"""

import os
import time
import json
import torch
from faster_whisper import WhisperModel

# ============ CONFIGURATION ============
AUDIO_FILE = "sample_data/sample_video.mp4"  # Change if your filename is different
MODEL_SIZE = "base"  # Options: tiny, base, small, medium, large-v3
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
COMPUTE_TYPE = "float16"  # RTX 5060 (Blackwell) needs float16, not int8
# ============ TRANSCRIPTION ============

def transcribe_audio(audio_path: str, model_size: str = MODEL_SIZE):
    """
    Transcribe audio/video file using faster-whisper
    
    Args:
        audio_path: Path to audio or video file
        model_size: Whisper model size (tiny, base, small, medium, large-v3)
    
    Returns:
        List of transcript segments with timestamps
    """
    
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    
    print(f"🎤 Loading Whisper model: {model_size} on {DEVICE}...")
    start_load = time.time()
    
    model = WhisperModel(
        model_size,
        device=DEVICE,
        compute_type=COMPUTE_TYPE,
        download_root="./models"  # Cache models locally
    )
    
    load_time = time.time() - start_load
    print(f"✅ Model loaded in {load_time:.2f}s\n")
    
    print(f"🎧 Transcribing: {audio_path}...")
    start_transcribe = time.time()
    
    segments, info = model.transcribe(
        audio_path,
        beam_size=1,  # Lower = faster, higher = more accurate (default=5)
        language="en",  # Force English (remove this line for auto-detection)
        vad_filter=True,  # Voice Activity Detection - skip silence
        vad_parameters=dict(min_silence_duration_ms=500)
    )
    
    # Convert generator to list and collect results
    transcript_segments = []
    for segment in segments:
        transcript_segments.append({
            "start": round(segment.start, 2),
            "end": round(segment.end, 2),
            "text": segment.text.strip()
        })
    
    transcribe_time = time.time() - start_transcribe
    
    return transcript_segments, {
        "model_load_time": round(load_time, 2),
        "transcription_time": round(transcribe_time, 2),
        "language": info.language,
        "language_probability": round(info.language_probability, 2),
        "duration": round(info.duration, 2)
    }


# ============ MAIN TEST ============

def main():
    print("="*60)
    print("FASTER-WHISPER PROOF-OF-CONCEPT TEST")
    print("="*60)
    print(f"Device: {DEVICE}")
    print(f"Model: {MODEL_SIZE}")
    print(f"Compute Type: {COMPUTE_TYPE}")
    print(f"File: {AUDIO_FILE}")
    print("="*60 + "\n")
    
    try:
        # Run transcription
        segments, metrics = transcribe_audio(AUDIO_FILE)
        
        # Display results
        print("\n" + "="*60)
        print("TRANSCRIPTION RESULTS")
        print("="*60)
        
        print(f"\n📊 METRICS:")
        print(f"  Model load time:      {metrics['model_load_time']}s")
        print(f"  Transcription time:   {metrics['transcription_time']}s")
        print(f"  Audio duration:       {metrics['duration']}s")
        print(f"  Real-time factor:     {metrics['transcription_time'] / metrics['duration']:.2f}x")
        print(f"  Detected language:    {metrics['language']} ({metrics['language_probability']*100:.1f}% confidence)")
        
        print(f"\n📝 TRANSCRIPT ({len(segments)} segments):\n")
        
        for i, seg in enumerate(segments[:10], 1):  # Show first 10 segments
            timestamp = f"[{seg['start']:.1f}s - {seg['end']:.1f}s]"
            print(f"{i:2d}. {timestamp:20s} {seg['text']}")
        
        if len(segments) > 10:
            print(f"\n... and {len(segments) - 10} more segments")
        
        # Save full transcript to JSON
        output_file = "sample_data/transcript_output.json"
        with open(output_file, "w") as f:
            json.dump({
                "segments": segments,
                "metrics": metrics
            }, f, indent=2)
        
        print(f"\n💾 Full transcript saved to: {output_file}")
        
        # Performance assessment
        print("\n" + "="*60)
        print("PERFORMANCE ASSESSMENT")
        print("="*60)
        
        rtf = metrics['transcription_time'] / metrics['duration']
        
        if rtf < 0.1:
            grade = "🌟 EXCELLENT"
            comment = "Extremely fast! Well under target."
        elif rtf < 0.3:
            grade = "✅ GOOD"
            comment = "Fast enough for production."
        elif rtf < 0.5:
            grade = "⚠️  ACCEPTABLE"
            comment = "Meets basic requirements."
        else:
            grade = "❌ TOO SLOW"
            comment = "Consider using 'tiny' model or optimizing."
        
        print(f"Real-time factor: {rtf:.2f}x → {grade}")
        print(f"Assessment: {comment}")
        
        if rtf > 0.3:
            print("\n💡 Optimization suggestions:")
            print("  - Try smaller model: 'tiny' instead of 'base'")
            print("  - Reduce beam_size to 1 (already done)")
            print("  - Ensure CUDA is being used (check GPU)")
        
        print("="*60)
        
    except FileNotFoundError as e:
        print(f"\n❌ ERROR: {e}")
        print("\nMake sure your audio file is at: sample_data/sample_video.mp4")
        print("Or update the AUDIO_FILE variable in this script.")
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()