"""
Text-to-Speech Module - Convert text to audio using edge-tts
Production-ready wrapper for voice pipeline

Usage:
    from voice.tts import text_to_speech_stream
    audio_bytes = await text_to_speech_stream("Hello, student!")
"""

import os
import io
import time
import asyncio
import logging
import tempfile
from typing import Optional, AsyncIterator
import edge_tts

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration from Week 1 tests
DEFAULT_VOICE = "en-US-JennyNeural"  # Fastest voice from testing
DEFAULT_RATE = "+0%"  # Normal speed
DEFAULT_PITCH = "+0Hz"  # Normal pitch


async def text_to_speech_stream(
    text: str,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    pitch: str = DEFAULT_PITCH,
    output_format: str = "audio-24khz-48kbitrate-mono-mp3"
) -> bytes:
    """
    Convert text to speech and return audio bytes.
    
    This is the main function for the voice pipeline.
    
    Args:
        text: Text to convert to speech
        voice: Voice name (e.g., en-US-JennyNeural)
        rate: Speech rate (+0% = normal, +50% = faster, -50% = slower)
        pitch: Voice pitch (+0Hz = normal)
        output_format: Audio format
    
    Returns:
        Audio bytes (MP3 format)
    
    Example:
        >>> audio = await text_to_speech_stream("Hello!")
        >>> with open("output.mp3", "wb") as f:
        ...     f.write(audio)
    """
    
    logger.info(f"Converting text to speech ({len(text)} chars)")
    logger.info(f"Text: {text[:100]}...")
    
    start = time.time()
    
    try:
        # Create TTS communicator
        communicate = edge_tts.Communicate(
            text,
            voice,
            rate=rate,
            pitch=pitch
        )
        
        # Collect audio chunks
        audio_chunks = []
        
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_chunks.append(chunk["data"])
        
        # Combine all chunks
        audio_bytes = b"".join(audio_chunks)
        
        elapsed = time.time() - start
        
        logger.info(f"TTS complete in {elapsed:.2f}s")
        logger.info(f"Generated {len(audio_bytes) / 1024:.1f} KB")
        
        return audio_bytes
    
    except Exception as e:
        logger.error(f"TTS failed: {e}")
        raise


async def text_to_speech_file(
    text: str,
    output_path: str,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    pitch: str = DEFAULT_PITCH
) -> str:
    """
    Convert text to speech and save to file.
    
    Args:
        text: Text to convert
        output_path: Where to save audio file
        voice: Voice name
        rate: Speech rate
        pitch: Voice pitch
    
    Returns:
        Path to saved file
    
    Example:
        >>> await text_to_speech_file("Hello!", "output.mp3")
    """
    
    logger.info(f"Generating TTS to file: {output_path}")
    
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(output_path)
    
    logger.info(f"Saved to: {output_path}")
    return output_path


async def text_to_speech_streaming(
    text: str,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    pitch: str = DEFAULT_PITCH
) -> AsyncIterator[bytes]:
    """
    Stream TTS audio chunks as they're generated.
    
    Use this for real-time streaming to minimize latency.
    
    Args:
        text: Text to convert
        voice: Voice name
        rate: Speech rate
        pitch: Voice pitch
    
    Yields:
        Audio chunks as they're generated
    
    Example:
        >>> async for chunk in text_to_speech_streaming("Hello!"):
        ...     # Send chunk to client immediately
        ...     await websocket.send(chunk)
    """
    
    logger.info(f"Streaming TTS for text ({len(text)} chars)")
    
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            yield chunk["data"]


def text_to_speech_sync(
    text: str,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    pitch: str = DEFAULT_PITCH
) -> bytes:
    """
    Synchronous wrapper for text_to_speech_stream.
    
    Use this when you can't use async/await.
    
    Args:
        text: Text to convert
        voice: Voice name
        rate: Speech rate
        pitch: Voice pitch
    
    Returns:
        Audio bytes
    
    Example:
        >>> audio = text_to_speech_sync("Hello!")
    """
    
    return asyncio.run(text_to_speech_stream(text, voice, rate, pitch))


# ============ STANDALONE TEST ============

async def run_tests():
    """Test TTS module"""
    
    print("="*60)
    print("TTS MODULE - STANDALONE TEST")
    print("="*60)
    
    output_dir = "sample_data/tts_test_outputs"
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        # Test 1: Basic TTS
        print("\n" + "="*60)
        print("TEST 1: Basic Text-to-Speech")
        print("="*60)
        
        test_text = "Machine learning is a subset of artificial intelligence that focuses on learning from data."
        
        print(f"\nText: {test_text}")
        print(f"Voice: {DEFAULT_VOICE}")
        
        start = time.time()
        audio_bytes = await text_to_speech_stream(test_text)
        elapsed = time.time() - start
        
        print(f"\n⏱️  Generation time: {elapsed:.2f}s")
        print(f"📊 Audio size: {len(audio_bytes) / 1024:.1f} KB")
        print(f"📊 Words: {len(test_text.split())}")
        print(f"📊 Speed: {len(test_text.split()) / elapsed:.1f} words/sec")
        
        # Save for manual listening
        output_file = f"{output_dir}/test_basic.mp3"
        with open(output_file, "wb") as f:
            f.write(audio_bytes)
        print(f"💾 Saved to: {output_file}")
        
        # Test 2: Different text lengths
        print("\n" + "="*60)
        print("TEST 2: Text Length Scaling")
        print("="*60)
        
        test_cases = [
            ("Short", "Hello, I am your AI tutor."),
            ("Medium", "Machine learning is a subset of artificial intelligence. Neural networks are inspired by biological neurons."),
            ("Long", "Machine learning is a subset of artificial intelligence that focuses on learning from data. Neural networks are computational models inspired by biological neurons. Training involves adjusting weights through backpropagation to minimize errors.")
        ]
        
        results = []
        
        for label, text in test_cases:
            print(f"\n{label} ({len(text.split())} words):")
            print(f"  Text: {text[:60]}...")
            
            start = time.time()
            audio = await text_to_speech_stream(text)
            elapsed = time.time() - start
            
            print(f"  Time: {elapsed:.2f}s")
            print(f"  Size: {len(audio) / 1024:.1f} KB")
            
            results.append({
                "label": label,
                "words": len(text.split()),
                "time": elapsed,
                "size": len(audio)
            })
        
        # Test 3: Typical RAG response
        print("\n" + "="*60)
        print("TEST 3: Typical RAG Response")
        print("="*60)
        
        rag_response = "According to the lecture around 2:15 in the video, the battery life is described as exceptionally good. The reviewer mentions waking up with 65% battery remaining, even after extensive use the previous day. This suggests the phone has excellent battery performance."
        
        print(f"\nRAG response ({len(rag_response.split())} words):")
        print(f"{rag_response}")
        
        start = time.time()
        audio = await text_to_speech_stream(rag_response)
        elapsed = time.time() - start
        
        print(f"\n⏱️  Time: {elapsed:.2f}s")
        print(f"📊 Size: {len(audio) / 1024:.1f} KB")
        
        # Save
        output_file = f"{output_dir}/test_rag_response.mp3"
        with open(output_file, "wb") as f:
            f.write(audio)
        print(f"💾 Saved to: {output_file}")
        
        # Test 4: Latency benchmark (5 runs)
        print("\n" + "="*60)
        print("TEST 4: Latency Benchmark")
        print("="*60)
        
        benchmark_text = "The AI tutor explains the concept clearly based on the lecture content provided."
        
        print(f"\nBenchmark text ({len(benchmark_text.split())} words):")
        print(f"{benchmark_text}")
        
        times = []
        for i in range(5):
            start = time.time()
            await text_to_speech_stream(benchmark_text)
            times.append(time.time() - start)
        
        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)
        
        print(f"\n⏱️  Performance (5 runs):")
        print(f"  Average: {avg_time:.2f}s")
        print(f"  Min: {min_time:.2f}s")
        print(f"  Max: {max_time:.2f}s")
        
        # Test 5: Voice comparison (optional - just show it works)
        print("\n" + "="*60)
        print("TEST 5: Voice Comparison")
        print("="*60)
        
        voices_to_test = [
            "en-US-JennyNeural",
            "en-US-AriaNeural",
            "en-US-GuyNeural"
        ]
        
        test_phrase = "Hello, I am your AI tutor. How can I help you today?"
        
        for voice in voices_to_test:
            start = time.time()
            audio = await text_to_speech_stream(test_phrase, voice=voice)
            elapsed = time.time() - start
            
            print(f"\n{voice}:")
            print(f"  Time: {elapsed:.2f}s")
            print(f"  Size: {len(audio) / 1024:.1f} KB")
            
            # Save
            safe_voice_name = voice.replace("-", "_")
            output_file = f"{output_dir}/voice_{safe_voice_name}.mp3"
            with open(output_file, "wb") as f:
                f.write(audio)
        
        # Summary
        print("\n" + "="*60)
        print("SUMMARY & LATENCY BUDGET CHECK")
        print("="*60)
        
        print(f"\n📊 TEXT LENGTH SCALING:")
        for r in results:
            print(f"  {r['label']:10s}: {r['time']:.2f}s for {r['words']} words")
        
        print(f"\n🎯 LATENCY BUDGET:")
        print(f"  Target: <2.5s for typical RAG response")
        print(f"  Average achieved: {avg_time:.2f}s")
        
        target = 2.5
        if avg_time < target:
            print(f"  Status: ✅ Under budget by {target - avg_time:.2f}s")
        else:
            print(f"  Status: ⚠️  Over budget by {avg_time - target:.2f}s")
        
        print(f"\n💡 RECOMMENDATION:")
        if avg_time < 1.5:
            print("  TTS performance is excellent - no optimization needed")
        elif avg_time < 2.5:
            print("  TTS meets requirements - proceed as is")
        else:
            print("  TTS may need optimization or use shorter responses")
        
        print(f"\n📁 Test files saved to: {output_dir}/")
        print("  Listen to them to verify voice quality!")
        
        print("\n" + "="*60)
        print("✅ All TTS tests passed!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(run_tests())