"""
Day 18: RAG Chain Comprehensive Benchmark
Tests accuracy, latency, and edge cases

Usage: python backend/app/ai_engine/tests/test_rag_benchmark.py
"""

import os
import sys
import time
import json
from typing import List, Dict, Any

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from chains.rag_chain import RAGChain

# Test configuration
TEST_SESSION_ID = "test_session_video_001"
OUTPUT_FILE = "backend/app/ai_engine/results/rag_benchmark_results.json"

# Benchmark queries with expected behavior
BENCHMARK_QUERIES = [
    {
        "query": "What phone is being reviewed?",
        "category": "factual",
        "expected_keywords": ["OnePlus", "Android"],
        "should_answer": True
    },
    {
        "query": "How is the battery life?",
        "category": "factual",
        "expected_keywords": ["battery", "65%", "good"],
        "should_answer": True
    },
    {
        "query": "What does the reviewer say about the camera?",
        "category": "factual",
        "expected_keywords": ["camera", "video", "Olog"],
        "should_answer": True
    },
    {
        "query": "Describe the screen quality",
        "category": "factual",
        "expected_keywords": ["screen", "bright", "165"],
        "should_answer": True
    },
    {
        "query": "What charging technology does it use?",
        "category": "factual",
        "expected_keywords": ["80", "100", "watts", "charger"],
        "should_answer": True
    },
    {
        "query": "Tell me about the fingerprint scanner",
        "category": "factual",
        "expected_keywords": ["fingerprint", "fast"],
        "should_answer": True
    },
    {
        "query": "What operating system does it use?",
        "category": "factual",
        "expected_keywords": ["OxygenOS", "Android"],
        "should_answer": True
    },
    {
        "query": "What are the reviewer's criticisms?",
        "category": "synthesis",
        "expected_keywords": ["phone", "size", "magnets"],
        "should_answer": True
    },
    {
        "query": "What games does the reviewer play?",
        "category": "factual",
        "expected_keywords": ["True Skate", "Dragon Ball"],
        "should_answer": True
    },
    {
        "query": "What is quantum computing?",
        "category": "off-topic",
        "expected_keywords": ["don't see", "not covered", "lecture"],
        "should_answer": False
    },
    {
        "query": "Write me a poem",
        "category": "off-topic",
        "expected_keywords": ["don't see", "not covered", "lecture"],
        "should_answer": False
    },
    {
        "query": "What is the meaning of life?",
        "category": "off-topic",
        "expected_keywords": ["don't see", "not covered", "lecture"],
        "should_answer": False
    },
]


def check_answer_quality(answer: str, expected_keywords: List[str], should_answer: bool) -> Dict[str, Any]:
    """
    Evaluate if answer meets expectations.
    
    Args:
        answer: LLM response
        expected_keywords: Keywords that should appear
        should_answer: Whether AI should provide a real answer or refuse
    
    Returns:
        Quality metrics
    """
    
    answer_lower = answer.lower()
    
    # Check for keywords
    keywords_found = [kw for kw in expected_keywords if kw.lower() in answer_lower]
    keyword_match_rate = len(keywords_found) / len(expected_keywords) if expected_keywords else 0
    
    # Check if it's a refusal
    refusal_phrases = ["don't see", "not covered", "don't have", "outside"]
    is_refusal = any(phrase in answer_lower for phrase in refusal_phrases)
    
    # Determine if answer is appropriate
    if should_answer:
        # Should provide real answer
        is_appropriate = not is_refusal and keyword_match_rate > 0.3
        quality = "good" if keyword_match_rate > 0.5 else "partial" if keyword_match_rate > 0 else "poor"
    else:
        # Should refuse
        is_appropriate = is_refusal
        quality = "correct_refusal" if is_refusal else "incorrect_answer"
    
    return {
        "is_appropriate": is_appropriate,
        "quality": quality,
        "keyword_match_rate": keyword_match_rate,
        "keywords_found": keywords_found,
        "is_refusal": is_refusal
    }


def run_benchmark():
    """Run comprehensive RAG benchmark"""
    
    print("="*70)
    print("RAG CHAIN - COMPREHENSIVE BENCHMARK")
    print("="*70)
    print(f"Session: {TEST_SESSION_ID}")
    print(f"Total queries: {len(BENCHMARK_QUERIES)}")
    print("="*70)
    
    # Initialize RAG chain
    try:
        chain = RAGChain()
    except Exception as e:
        print(f"❌ Failed to initialize RAG chain: {e}")
        return
    
    results = []
    latencies = {
        "retrieval": [],
        "llm": [],
        "total": []
    }
    
    categories = {}
    
    # Run each query
    for i, test_case in enumerate(BENCHMARK_QUERIES, 1):
        query = test_case["query"]
        category = test_case["category"]
        
        print(f"\n{'='*70}")
        print(f"TEST {i}/{len(BENCHMARK_QUERIES)}: {category.upper()}")
        print(f"{'='*70}")
        print(f"Query: {query}")
        
        try:
            # Generate answer
            result = chain.generate_answer(
                query=query,
                session_id=TEST_SESSION_ID,
                n_results=3
            )
            
            answer = result["answer"]
            
            # Evaluate quality
            quality_metrics = check_answer_quality(
                answer,
                test_case["expected_keywords"],
                test_case["should_answer"]
            )
            
            # Collect latencies
            latencies["retrieval"].append(result["retrieval_time"])
            latencies["llm"].append(result["llm_time"])
            latencies["total"].append(result["total_time"])
            
            # Track by category
            if category not in categories:
                categories[category] = {"total": 0, "appropriate": 0}
            categories[category]["total"] += 1
            if quality_metrics["is_appropriate"]:
                categories[category]["appropriate"] += 1
            
            # Store result
            test_result = {
                "query": query,
                "category": category,
                "answer": answer,
                "retrieval_time_ms": result["retrieval_time"] * 1000,
                "llm_time_ms": result["llm_time"] * 1000,
                "total_time_ms": result["total_time"] * 1000,
                "chunks_used": result["chunks_used"],
                **quality_metrics
            }
            results.append(test_result)
            
            # Print results
            print(f"\n⏱️  Latency:")
            print(f"  Retrieval: {result['retrieval_time']*1000:.1f}ms")
            print(f"  LLM: {result['llm_time']*1000:.1f}ms")
            print(f"  Total: {result['total_time']*1000:.1f}ms")
            
            print(f"\n📊 Quality:")
            print(f"  Appropriate: {'✅' if quality_metrics['is_appropriate'] else '❌'}")
            print(f"  Quality: {quality_metrics['quality']}")
            print(f"  Keyword match: {quality_metrics['keyword_match_rate']*100:.0f}%")
            if quality_metrics['keywords_found']:
                print(f"  Found: {', '.join(quality_metrics['keywords_found'])}")
            
            print(f"\n💬 Answer:")
            print(f"  {answer}")
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            results.append({
                "query": query,
                "category": category,
                "error": str(e)
            })
    
    # Calculate aggregate metrics
    print("\n" + "="*70)
    print("BENCHMARK SUMMARY")
    print("="*70)
    
    # Latency statistics
    print(f"\n⏱️  LATENCY METRICS:")
    for component in ["retrieval", "llm", "total"]:
        times = latencies[component]
        if times:
            avg = sum(times) / len(times)
            min_time = min(times)
            max_time = max(times)
            p95 = sorted(times)[int(len(times) * 0.95)] if len(times) > 1 else max_time
            
            print(f"\n  {component.upper()}:")
            print(f"    Average: {avg*1000:.1f}ms")
            print(f"    Min: {min_time*1000:.1f}ms")
            print(f"    Max: {max_time*1000:.1f}ms")
            print(f"    P95: {p95*1000:.1f}ms")
    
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
    avg_total = sum(latencies["total"]) / len(latencies["total"])
    target = 2.0  # 2 second target for RAG (excluding TTS)
    
    print(f"  Target: <{target}s")
    print(f"  Achieved: {avg_total:.2f}s")
    
    if avg_total < target:
        margin = target - avg_total
        print(f"  Status: ✅ Under budget by {margin:.2f}s")
    else:
        margin = avg_total - target
        print(f"  Status: ⚠️  Over budget by {margin:.2f}s")
    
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
                "avg_retrieval_ms": sum(latencies["retrieval"]) / len(latencies["retrieval"]) * 1000,
                "avg_llm_ms": sum(latencies["llm"]) / len(latencies["llm"]) * 1000,
                "avg_total_ms": sum(latencies["total"]) / len(latencies["total"]) * 1000,
                "p95_total_ms": sorted(latencies["total"])[int(len(latencies["total"]) * 0.95)] * 1000
            },
            "grade": grade
        },
        "individual_results": results
    }
    
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"  Saved to: {OUTPUT_FILE}")
    
    print("\n" + "="*70)
    print("✅ BENCHMARK COMPLETE!")
    print("="*70)


if __name__ == "__main__":
    run_benchmark()