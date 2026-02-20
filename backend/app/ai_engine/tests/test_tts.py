"""
Day 4: Edge-TTS Proof-of-Concept Test
Tests Microsoft Edge TTS for voice synthesis with performance metrics.

Usage: python backend/app/ai_engine/tests/test_tts.py
"""

import os
import time
import asyncio
import edge_tts

# ============ CONFIGURATION ============
OUTPUT_DIR = "sample_data/tts_outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Voice options to test
VOICES_TO_TEST = [
    "en-US-AriaNeural",      # Female, natural
    "en-US-GuyNeural",       # Male, professional
    "en-GB-SoniaNeural",     # British female
    "en-US-JennyNeural",     # Female, friendly
]

# Test texts of different lengths
TEST_TEXTS = {
    "short": "Machine learning is a subset of artificial intelligence.",
    "medium": "Machine learning is a subset of artificial intelligence that focuses on teaching computers to learn from data without explicit programming. Neural networks are computational models inspired by biological neurons.",
    "long": "Machine learning is a subset of artificial intelligence that focuses on teaching computers to learn from data without explicit programming. Neural networks are computational models inspired by biological neurons. They consist of layers of interconnected nodes that process information. Training a neural network involves adjusting weights through backpropagation to minimize the difference between predicted and actual outputs. This process allows the network to learn patterns and make accurate predictions on new data."
}

# ============ TEST FUNCTIONS ============

async def test_basic_tts(voice: str, text: str, filename: str):
    """Test basic TTS generation"""
    
    print(f"\nTesting voice: {voice}")
    print(f"Text length: {len(text.split())} words")
    print(f"Text: {text[:80]}{'...' if len(text) > 80 else ''}")
    
    start = time.time()
    
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(filename)
    
    elapsed = time.time() - start
    
    # Get file size
    file_size = os.path.getsize(filename) / 1024  # KB
    
    print(f"✅ Generated: {filename}")
    print(f"⏱️  Time: {elapsed:.2f}s")
    print(f"📊 File size: {file_size:.1f} KB")
    print(f"📊 Speed: {len(text.split()) / elapsed:.1f} words/sec")
    
    return elapsed, file_size


async def test_sentence_streaming():
    """Test sentence-by-sentence generation (for streaming pipeline)"""
    
    print("\n" + "="*60)
    print("TEST: Sentence-by-Sentence Streaming")
    print("="*60)
    
    # Simulate LLM generating response sentence-by-sentence
    sentences = [
        "Machine learning is a subset of artificial intelligence.",
        "It focuses on teaching computers to learn from data.",
        "Neural networks are inspired by biological neurons.",
        "They process information through interconnected layers."
    ]
    
    print(f"\nGenerating {len(sentences)} sentences as they arrive...")
    print("(This simulates the streaming voice pipeline)\n")
    
    total_time = 0
    sentence_times = []
    
    for i, sentence in enumerate(sentences, 1):
        print(f"Sentence {i}: {sentence}")
        
        start = time.time()
        
        filename = f"{OUTPUT_DIR}/stream_sentence_{i}.mp3"
        communicate = edge_tts.Communicate(sentence, "en-US-AriaNeural")
        await communicate.save(filename)
        
        elapsed = time.time() - start
        total_time += elapsed
        sentence_times.append(elapsed)
        
        print(f"  ⏱️  Generated in: {elapsed:.2f}s")
    
    print(f"\n📊 STREAMING METRICS:")
    print(f"  Total time: {total_time:.2f}s")
    print(f"  Average per sentence: {total_time/len(sentences):.2f}s")
    print(f"  Max sentence time: {max(sentence_times):.2f}s")
    print(f"  Min sentence time: {min(sentence_times):.2f}s")
    
    return total_time, sentence_times


async def test_voice_comparison():
    """Compare different voices"""
    
    print("\n" + "="*60)
    print("TEST: Voice Quality Comparison")
    print("="*60)
    
    test_text = "Hello, I am your AI tutor. Let me explain this concept to you."
    
    results = {}
    
    for voice in VOICES_TO_TEST:
        filename = f"{OUTPUT_DIR}/voice_comparison_{voice.replace('-', '_')}.mp3"
        elapsed, file_size = await test_basic_tts(voice, test_text, filename)
        results[voice] = {"time": elapsed, "size": file_size}
    
    print("\n" + "="*60)
    print("VOICE COMPARISON SUMMARY")
    print("="*60)
    
    for voice, metrics in results.items():
        print(f"{voice:30s} - {metrics['time']:.2f}s, {metrics['size']:.1f}KB")
    
    # Recommend fastest voice
    fastest = min(results.items(), key=lambda x: x[1]['time'])
    print(f"\n🏆 Fastest voice: {fastest[0]} ({fastest[1]['time']:.2f}s)")
    
    return results


async def test_length_scaling():
    """Test how generation time scales with text length"""
    
    print("\n" + "="*60)
    print("TEST: Generation Time vs Text Length")
    print("="*60)
    
    results = {}
    
    for label, text in TEST_TEXTS.items():
        filename = f"{OUTPUT_DIR}/length_test_{label}.mp3"
        
        print(f"\n{label.upper()} text ({len(text.split())} words):")
        elapsed, file_size = await test_basic_tts("en-US-AriaNeural", text, filename)
        
        results[label] = {
            "words": len(text.split()),
            "time": elapsed,
            "size": file_size,
            "words_per_sec": len(text.split()) / elapsed
        }
    
    print("\n" + "="*60)
    print("LENGTH SCALING SUMMARY")
    print("="*60)
    
    for label, metrics in results.items():
        print(f"{label:10s}: {metrics['words']:3d} words → {metrics['time']:.2f}s ({metrics['words_per_sec']:.1f} words/sec)")
    
    return results


async def test_latency_for_rag():
    """Test realistic TTS latency for RAG responses"""
    
    print("\n" + "="*60)
    print("TEST: RAG Response Latency (Realistic Use Case)")
    print("="*60)
    
    # Simulate typical RAG responses (1-3 sentences, 15-40 words)
    rag_responses = [
        "Machine learning is a subset of artificial intelligence that focuses on teaching computers to learn from data.",  # 17 words
        "Neural networks consist of layers of interconnected nodes that process information through weighted connections.",  # 14 words
        "Training involves adjusting weights through backpropagation to minimize the difference between predicted and actual outputs. This iterative process allows the network to learn patterns.",  # 24 words
        "The answer to your question can be found at timestamp 5:30 in the lecture, where the professor explains this concept in detail."  # 23 words
    ]
    
    times = []
    
    for i, response in enumerate(rag_responses, 1):
        filename = f"{OUTPUT_DIR}/rag_response_{i}.mp3"
        
        word_count = len(response.split())
        print(f"\nResponse {i} ({word_count} words):")
        print(f"  Text: {response[:70]}...")
        
        start = time.time()
        communicate = edge_tts.Communicate(response, "en-US-AriaNeural")
        await communicate.save(filename)
        elapsed = time.time() - start
        
        times.append(elapsed)
        print(f"  ⏱️  Time: {elapsed:.2f}s")
    
    avg_time = sum(times) / len(times)
    max_time = max(times)
    
    print(f"\n📊 RAG TTS METRICS:")
    print(f"  Average time: {avg_time:.2f}s")
    print(f"  Max time: {max_time:.2f}s")
    print(f"  Min time: {min(times):.2f}s")
    
    # Assess against target
    target = 0.5
    print(f"\n🎯 LATENCY BUDGET:")
    print(f"  Target: <{target}s")
    print(f"  Average actual: {avg_time:.2f}s")
    
    if avg_time < target:
        print(f"  Status: ✅ Under budget by {(target - avg_time):.2f}s")
    else:
        print(f"  Status: ⚠️  Over budget by {(avg_time - target):.2f}s")
    
    return avg_time, max_time, times


# ============ MAIN TEST SUITE ============

async def main():
    print("="*60)
    print("EDGE-TTS PROOF-OF-CONCEPT TEST")
    print("="*60)
    print(f"Output directory: {OUTPUT_DIR}")
    print("="*60)
    
    try:
        # Test 1: Voice comparison
        voice_results = await test_voice_comparison()
        
        # Test 2: Length scaling
        length_results = await test_length_scaling()
        
        # Test 3: Sentence streaming
        stream_time, sentence_times = await test_sentence_streaming()
        
        # Test 4: RAG latency (most important)
        rag_avg, rag_max, rag_times = await test_latency_for_rag()
        
        # Final summary
        print("\n" + "="*60)
        print("FINAL SUMMARY & RECOMMENDATIONS")
        print("="*60)
        
        print(f"\n🎤 RECOMMENDED VOICE:")
        fastest_voice = min(voice_results.items(), key=lambda x: x[1]['time'])
        print(f"  {fastest_voice[0]} ({fastest_voice[1]['time']:.2f}s average)")
        
        print(f"\n⚡ PERFORMANCE:")
        print(f"  Short responses (15-25 words): {rag_avg:.2f}s average")
        print(f"  Worst case: {rag_max:.2f}s")
        print(f"  Sentence-by-sentence streaming: {stream_time/4:.2f}s per sentence")
        
        print(f"\n🎯 LATENCY BUDGET STATUS:")
        print(f"  Target: <0.5s")
        print(f"  Achieved: {rag_avg:.2f}s")
        
        if rag_avg < 0.5:
            print(f"  Status: ✅ EXCELLENT - {((0.5 - rag_avg)/0.5)*100:.1f}% under budget")
        else:
            print(f"  Status: ⚠️  OVER BUDGET - Needs optimization")
        
        print(f"\n📦 GENERATED FILES:")
        print(f"  All audio samples saved to: {OUTPUT_DIR}/")
        print(f"  Total files: {len(os.listdir(OUTPUT_DIR))}")
        
        print("\n💡 RECOMMENDATIONS:")
        if rag_avg < 0.3:
            print("  • TTS is very fast - no optimization needed")
        elif rag_avg < 0.5:
            print("  • TTS meets requirements - proceed as is")
        else:
            print("  • Consider pre-generating common phrases")
            print("  • Use shorter sentences in streaming mode")
        
        print("\n" + "="*60)
        print("✅ All TTS tests completed!")
        print("="*60)
        
        # Save results
        results_summary = {
            "recommended_voice": fastest_voice[0],
            "rag_latency": {
                "average": rag_avg,
                "max": rag_max,
                "target": 0.5,
                "status": "pass" if rag_avg < 0.5 else "fail"
            },
            "voice_comparison": voice_results,
            "streaming": {
                "total_time": stream_time,
                "avg_per_sentence": stream_time / 4
            }
        }
        
        import json
        with open("backend/app/ai_engine/results/tts_test_results.json", "w") as f:
            json.dump(results_summary, f, indent=2)
        
        print("\n💾 Results saved to: backend/app/ai_engine/results/tts_test_results.json")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())