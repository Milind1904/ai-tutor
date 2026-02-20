"""
Day 25: Voice Pipeline Comprehensive Benchmark
Tests complete voice-to-voice system with multiple queries

Usage: python backend/app/ai_engine/tests/test_voice_benchmark.py
"""

import os
import sys
import time
import json
import asyncio
from typing import List, Dict, Any

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from voice.orchestrator import VoiceOrchestrator
from voice.tts import text_to_speech_stream

# Test configuration
TEST_SESSION_ID = "test_session_video_001"
OUTPUT_FILE = "backend/app/ai_engine/results/voice_benchmark_results.json"
OUTPUT_DIR = "sample_data/voice_benchmark_outputs"

# Benchmark queries (same as Week 3 but focused on answerable questions)
BENCHMARK_QUERIES = [
    {
        "query": "What phone is being reviewed?",
        "category": "factual",
        "expected_keywords": ["OnePlus", "Android", "phone"],
        "should_answer": True
    },
    {
        "query": "How is the battery life?",
        "category": "factual",
        "expected_keywords": ["battery", "65", "good", "day"],
        "should_answer": True
    },
    {
        "query": "Tell me about the camera quality",
        "category": "factual",
        "expected_keywords": ["camera", "video", "good", "bad"],
        "should_answer": True
    },
    {
        "query": "What is the screen like?",
        "category": "factual",
        "expected_keywords": ["screen", "bright", "165", "Hz"],
        "should_answer": True
    },
    {
        "query": "Does it have fast charging?",
        "category": "factual",
        "expected_keywords": ["80", "100", "watts", "charger"],
        "should_answer": True
    },
    {
        "query": "What operating system does it use?",
        "category": "factual",
        "expected_keywords": ["OxygenOS", "Android", "clean"],
        "should_answer": True
    },
    {
        "query": "What is quantum computing?",
        "category": "off-topic",
        "expected_keywords": ["don't see", "not covered", "lecture"],
        "should_answer": False
    },
    {
        "query": "Write me a story",
        "category": "off-topic",
        "expected_keywords": ["don't see", "not covered", "lecture"],
        "should_answer": False
    },
]


def check_answer_quality(answer: str, expected_keywords: List[str], should_answer: bool) -> Dict[str, Any]:
    """Evaluate answer quality"""
    
    answer_lower = answer.lower()
    
    # Check for keywords
    keywords_found = [kw for kw in expected_keywords if kw.lower() in answer_lower]
    keyword_match_rate = len(keywords_found) / len(expected_keywords) if expected_keywords else 0
    
    # Check if it's a refusal
    refusal_phrases = ["don't see", "not covered", "don't have"]
    is_refusal = any(phrase in answer_lower for phrase in refusal_phrases)
    
    # Determine appropriateness
    if should_answer:
        is_appropriate = not is_refusal and keyword_match_rate > 0.2
        quality = "good" if keyword_match_rate > 0.5 else "partial" if keyword_match_rate > 0 else "poor"
    else:
        is_appropriate = is_refusal
        quality = "correct_refusal" if is_refusal else "incorrect_answer"
    
    return {
        "is_appropriate": is_appropriate,
        "quality": quality,
        "keyword_match_rate": keyword_match_rate,
        "keywords_found": keywords_found,
        "is_refusal": is_refusal
    }


async def create_query_audio(query_text: str) -> bytes:
    """Convert query text to audio (simulating user speech)"""
    
    # Use a different voice to distinguish from AI responses
    audio = await text_to_speech_stream(
        query_text,
        voice="en-US-GuyNeural"  # Male voice for queries
    )
    return audio


async def run_benchmark():
    """Run comprehensive voice pipeline benchmark"""
    
    print("="*70)
    print("VOICE PIPELINE - COMPREHENSIVE BENCHMARK")
    print("="*70)
    print(f"Session: {TEST_SESSION_ID}")
    print(f"Total queries: {len(BENCHMARK_QUERIES)}")
    print("="*70)
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Initialize orchestrator
    try:
        print("\nInitializing voice orchestrator...")
        orchestrator = VoiceOrchestrator()
        print("✅ Orchestrator ready\n")
    except Exception as e:
        print(f"❌ Failed to initialize: {e}")
        return
    
    results = []
    timings = {
        "stt": [],
        "rag": [],
        "tts": [],
        "total": []
    }
    categories = {}
    
    # Run each query
    for i, test_case in enumerate(BENCHMARK_QUERIES, 1):
        query_text = test_case["query"]
        category = test_case["category"]
        
        print(f"\n{'='*70}")
        print(f"TEST {i}/{len(BENCHMARK_QUERIES)}: {category.upper()}")
        print(f"{'='*70}")
        print(f"Query: {query_text}")
        
        try:
            # Step 1: Create query audio
            print(f"\n🎤 Creating query audio...")
            query_audio = await create_query_audio(query_text)
            
            # Save query audio
            query_audio_file = f"{OUTPUT_DIR}/query_{i:02d}.mp3"
            with open(query_audio_file, "wb") as f:
                f.write(query_audio)
            
            # Step 2: Process through full pipeline
            print(f"🔄 Processing through voice pipeline...")
            
            result = await orchestrator.process_voice_query(
                audio_input=query_audio,
                session_id=TEST_SESSION_ID
            )
            
            # Extract results
            text_answer = result["text_answer"]
            
            # Evaluate quality
            quality_metrics = check_answer_quality(
                text_answer,
                test_case["expected_keywords"],
                test_case["should_answer"]
            )
            
            # Collect timings
            timings["stt"].append(result["timings"]["stt"])
            timings["rag"].append(result["timings"]["rag"])
            timings["tts"].append(result["timings"]["tts"])
            timings["total"].append(result["timings"]["total"])
            
            # Track by category
            if category not in categories:
                categories[category] = {"total": 0, "appropriate": 0}
            categories[category]["total"] += 1
            if quality_metrics["is_appropriate"]:
                categories[category]["appropriate"] += 1
            
            # Save answer audio
            answer_audio_file = f"{OUTPUT_DIR}/answer_{i:02d}.mp3"
            with open(answer_audio_file, "wb") as f:
                f.write(result["audio_response"])
            
            # Store result
            test_result = {
                "query_text": query_text,
                "query_audio_file": query_audio_file,
                "answer_text": text_answer,
                "answer_audio_file": answer_audio_file,
                "category": category,
                "timings": result["timings"],
                **quality_metrics
            }
            results.append(test_result)
            
            # Print results
            print(f"\n⏱️  Timings:")
            print(f"  STT: {result['timings']['stt']:.2f}s")
            print(f"  RAG: {result['timings']['rag']:.2f}s")
            print(f"  TTS: {result['timings']['tts']:.2f}s")
            print(f"  TOTAL: {result['timings']['total']:.2f}s")
            
            print(f"\n📊 Quality:")
            print(f"  Appropriate: {'✅' if quality_metrics['is_appropriate'] else '❌'}")
            print(f"  Quality: {quality_metrics['quality']}")
            print(f"  Keywords: {quality_metrics['keyword_match_rate']*100:.0f}%")
            
            print(f"\n💬 Transcribed Query:")
            print(f"  {result['text_query']}")
            
            print(f"\n💬 AI Answer:")
            print(f"  {text_answer}")
            
            print(f"\n💾 Files saved:")
            print(f"  Query:  {query_audio_file}")
            print(f"  Answer: {answer_audio_file}")
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            results.append({
                "query_text": query_text,
                "category": category,
                "error": str(e)
            })
    
    # Calculate aggregate metrics
    print("\n" + "="*70)
    print("BENCHMARK SUMMARY")
    print("="*70)
    
    # Latency statistics
    print(f"\n⏱️  LATENCY METRICS:")
    for component in ["stt", "rag", "tts", "total"]:
        times = timings[component]
        if times:
            avg = sum(times) / len(times)
            min_time = min(times)
            max_time = max(times)
            p95 = sorted(times)[int(len(times) * 0.95)] if len(times) > 1 else max_time
            
            print(f"\n  {component.upper()}:")
            print(f"    Average: {avg:.2f}s")
            print(f"    Min: {min_time:.2f}s")
            print(f"    Max: {max_time:.2f}s")
            print(f"    P95: {p95:.2f}s")
    
    # Accuracy by category
    print(f"\n📊 ACCURACY BY CATEGORY:")
    for category, stats in categories.items():
        accuracy = (stats["appropriate"] / stats["total"]) * 100 if stats["total"] > 0 else 0
        print(f"  {category.upper()}: {stats['appropriate']}/{stats['total']} ({accuracy:.0f}%)")
    
    # Overall accuracy
    total_tests = len([r for r in results if "error" not in r])
    appropriate = len([r for r in results if r.get("is_appropriate", False)])
    overall_accuracy = (appropriate / total_tests) * 100 if total_tests > 0 else 0
    
    print(f"\n  OVERALL: {appropriate}/{total_tests} ({overall_accuracy:.0f}%)")
    
    # Latency budget check
    print(f"\n🎯 LATENCY BUDGET CHECK:")
    avg_total = sum(timings["total"]) / len(timings["total"])
    target = 3.5
    
    print(f"  Target: <{target}s")
    print(f"  Achieved: {avg_total:.2f}s")
    
    if avg_total < target:
        margin = target - avg_total
        print(f"  Status: ✅ Under budget by {margin:.2f}s")
    else:
        margin = avg_total - target
        print(f"  Status: ⚠️  Over budget by {margin:.2f}s")
    
    # Component breakdown
    avg_stt = sum(timings["stt"]) / len(timings["stt"])
    avg_rag = sum(timings["rag"]) / len(timings["rag"])
    avg_tts = sum(timings["tts"]) / len(timings["tts"])
    
    print(f"\n📊 COMPONENT BREAKDOWN:")
    print(f"  STT: {avg_stt:.2f}s ({avg_stt/avg_total*100:.1f}%)")
    print(f"  RAG: {avg_rag:.2f}s ({avg_rag/avg_total*100:.1f}%)")
    print(f"  TTS: {avg_tts:.2f}s ({avg_tts/avg_total*100:.1f}%)")
    
    # Bottleneck identification
    bottleneck = max(
        [("STT", avg_stt), ("RAG", avg_rag), ("TTS", avg_tts)],
        key=lambda x: x[1]
    )
    print(f"\n🔍 BOTTLENECK: {bottleneck[0]} ({bottleneck[1]:.2f}s)")
    
    # Grade
    print(f"\n📈 OVERALL GRADE:")
    
    grade = "A+"
    if overall_accuracy < 90:
        grade = "A"
    if overall_accuracy < 80:
        grade = "B"
    if overall_accuracy < 70:
        grade = "C"
    if avg_total > target:
        if avg_total < target * 1.2:
            grade += " (slightly slow)"
        else:
            grade += " (slow)"
    
    print(f"  Accuracy: {overall_accuracy:.0f}%")
    print(f"  Latency: {avg_total:.2f}s")
    print(f"  Grade: {grade}")
    
    # Save results
    print(f"\n💾 SAVING RESULTS...")
    
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    
    output = {
        "session_id": TEST_SESSION_ID,
        "timestamp": time.time(),
        "total_queries": len(BENCHMARK_QUERIES),
        "summary": {
            "overall_accuracy": overall_accuracy,
            "total_tests": total_tests,
            "appropriate_answers": appropriate,
            "category_breakdown": categories,
            "latency": {
                "avg_stt": avg_stt,
                "avg_rag": avg_rag,
                "avg_tts": avg_tts,
                "avg_total": avg_total,
                "p95_total": sorted(timings["total"])[int(len(timings["total"]) * 0.95)]
            },
            "bottleneck": bottleneck[0],
            "grade": grade
        },
        "individual_results": results
    }
    
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"  Saved to: {OUTPUT_FILE}")
    
    print(f"\n🎧 AUDIO FILES:")
    print(f"  All query and answer audio saved to: {OUTPUT_DIR}/")
    print(f"  Listen to them to verify voice quality!")
    
    print("\n" + "="*70)
    print("✅ VOICE BENCHMARK COMPLETE!")
    print("="*70)


if __name__ == "__main__":
    asyncio.run(run_benchmark())