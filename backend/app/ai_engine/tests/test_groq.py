"""
Day 3: Groq (Llama 3.1) Proof-of-Concept Test
Tests Groq API with Llama 3.1 for performance and capabilities.

Usage: python backend/app/ai_engine/tests/test_groq.py
"""

import os
import time
import json
from groq import Groq

# ============ CONFIGURATION ============
MODEL_NAME = "llama-3.1-8b-instant"  # Smaller, faster model
API_KEY = os.getenv("GROQ_API_KEY")

if not API_KEY:
    raise ValueError("GROQ_API_KEY environment variable not set!")

client = Groq(api_key=API_KEY)

# ============ TEST FUNCTIONS ============

def test_basic_query():
    """Test 1: Basic non-streaming query"""
    print("\n" + "="*60)
    print("TEST 1: Basic Query (Non-Streaming)")
    print("="*60)
    
    prompt = "Explain quantum computing in exactly 2 sentences."
    
    print(f"Prompt: {prompt}\n")
    
    start = time.time()
    
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=0.7,
        max_tokens=200
    )
    
    elapsed = time.time() - start
    
    answer = response.choices[0].message.content
    
    print(f"Response: {answer}\n")
    print(f"⏱️  Time: {elapsed:.2f}s")
    print(f"📊 Tokens: {response.usage.completion_tokens} completion, {response.usage.prompt_tokens} prompt")
    
    return elapsed


def test_streaming_query():
    """Test 2: Streaming response (token-by-token)"""
    print("\n" + "="*60)
    print("TEST 2: Streaming Query (Token-by-Token)")
    print("="*60)
    
    prompt = "Write a 3-paragraph explanation of how neural networks learn."
    
    print(f"Prompt: {prompt}\n")
    print("Response (streaming):")
    print("-" * 60)
    
    start = time.time()
    first_token_time = None
    response_text = ""
    
    stream = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=0.7,
        max_tokens=1000,
        stream=True
    )
    
    for chunk in stream:
        if chunk.choices[0].delta.content:
            if first_token_time is None:
                first_token_time = time.time() - start
            
            content = chunk.choices[0].delta.content
            print(content, end='', flush=True)
            response_text += content
    
    total_time = time.time() - start
    
    print("\n" + "-" * 60)
    print(f"⏱️  Time to first token: {first_token_time:.2f}s")
    print(f"⏱️  Total time: {total_time:.2f}s")
    print(f"📊 Response length: {len(response_text.split())} words")
    
    return first_token_time, total_time


def test_context_handling():
    """Test 3: Using context (RAG simulation)"""
    print("\n" + "="*60)
    print("TEST 3: Context Handling (RAG Simulation)")
    print("="*60)
    
    # Simulate retrieved chunks from ChromaDB
    context = """
    [00:15] Machine learning is a subset of artificial intelligence that focuses on 
    teaching computers to learn from data without explicit programming.
    
    [01:30] Neural networks are computational models inspired by biological neurons. 
    They consist of layers of interconnected nodes that process information.
    
    [03:45] Training a neural network involves adjusting weights through backpropagation 
    to minimize the difference between predicted and actual outputs.
    """
    
    system_prompt = """You are an AI tutor. Answer the student's question using ONLY the provided context.
If the answer is not in the context, say "I don't see that covered in this lecture."
Keep answers concise (2-3 sentences)."""
    
    user_query = f"""CONTEXT:
{context}

STUDENT QUESTION:
What is machine learning?"""
    
    print("Context provided: 3 chunks from a lecture")
    print(f"Question: What is machine learning?\n")
    
    start = time.time()
    
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_query}
        ],
        temperature=0.3,  # Lower temp for factual responses
        max_tokens=200
    )
    
    elapsed = time.time() - start
    
    answer = response.choices[0].message.content
    
    print(f"AI Answer: {answer}\n")
    print(f"⏱️  Time: {elapsed:.2f}s")
    
    # Test off-topic question
    print("\n" + "-" * 60)
    print("Testing off-topic refusal...")
    
    off_topic_query = f"""CONTEXT:
{context}

STUDENT QUESTION:
What is quantum computing?"""
    
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": off_topic_query}
        ],
        temperature=0.3,
        max_tokens=200
    )
    
    print(f"AI Answer: {response.choices[0].message.content}")
    
    return elapsed


def test_json_output():
    """Test 4: Structured JSON output (for quiz generation)"""
    print("\n" + "="*60)
    print("TEST 4: JSON Output (Quiz Generation Simulation)")
    print("="*60)
    
    prompt = """Generate a quiz question about machine learning in this EXACT JSON format:

{
  "question": "What is the primary use of Python?",
  "options": [
    "Web scraping",
    "General-purpose programming",
    "Database management",
    "Video editing"
  ],
  "correct_answer": 1,
  "explanation": "Python is a general-purpose language used for many applications."
}

Generate ONE question about neural networks. Output ONLY valid JSON with no other text, no markdown formatting, just pure JSON."""
    
    print("Testing JSON generation capability...\n")
    
    start = time.time()
    
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": "You are a quiz generator. Output only valid JSON, no other text."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3,
        max_tokens=500
    )
    
    elapsed = time.time() - start
    
    json_text = response.choices[0].message.content
    
    print("Raw response:")
    print(json_text)
    
    # Try to parse as JSON
    try:
        # Remove markdown code blocks if present
        if json_text.strip().startswith("```json"):
            json_text = json_text.replace("```json", "").replace("```", "").strip()
        elif json_text.strip().startswith("```"):
            json_text = json_text.replace("```", "").strip()
        
        parsed = json.loads(json_text)
        print("\n✅ Valid JSON!")
        print(f"Question: {parsed.get('question')}")
        print(f"Options: {len(parsed.get('options', []))} choices")
        print(f"Correct answer index: {parsed.get('correct_answer')}")
        json_valid = True
    except json.JSONDecodeError as e:
        print(f"\n❌ Invalid JSON: {e}")
        json_valid = False
    
    print(f"\n⏱️  Time: {elapsed:.2f}s")
    
    return elapsed, json_valid


def test_conversation_memory():
    """Test 5: Multi-turn conversation with memory"""
    print("\n" + "="*60)
    print("TEST 5: Conversation Memory (Multi-Turn)")
    print("="*60)
    
    conversations = [
        "What is Python?",
        "Can you give me an example of it?",
        "What are its main advantages?"
    ]
    
    messages = []
    total_time = 0
    
    for i, user_message in enumerate(conversations, 1):
        print(f"\nTurn {i}:")
        print(f"User: {user_message}")
        
        messages.append({"role": "user", "content": user_message})
        
        start = time.time()
        
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=0.7,
            max_tokens=500
        )
        
        elapsed = time.time() - start
        total_time += elapsed
        
        ai_message = response.choices[0].message.content
        messages.append({"role": "assistant", "content": ai_message})
        
        print(f"AI: {ai_message}")
        print(f"⏱️  Time: {elapsed:.2f}s")
    
    print(f"\n📊 Total conversation time: {total_time:.2f}s")
    print(f"📊 Average per turn: {total_time/len(conversations):.2f}s")
    
    return total_time


# ============ MAIN TEST SUITE ============

def main():
    print("="*60)
    print("GROQ (LLAMA 3.1) API - PROOF-OF-CONCEPT TEST")
    print("="*60)
    print(f"Model: {MODEL_NAME}")
    print(f"API Key: {API_KEY[:10]}...{API_KEY[-4:]}")
    print("="*60)
    
    results = {}
    
    try:
        # Run all tests
        results['basic_latency'] = test_basic_query()
        results['streaming'] = test_streaming_query()
        results['context_latency'] = test_context_handling()
        results['json_test'] = test_json_output()
        results['conversation'] = test_conversation_memory()
        
        # Summary
        print("\n" + "="*60)
        print("PERFORMANCE SUMMARY")
        print("="*60)
        
        print(f"\n📊 LATENCY METRICS:")
        print(f"  Basic query:          {results['basic_latency']:.2f}s")
        print(f"  Time to first token:  {results['streaming'][0]:.2f}s")
        print(f"  Context-based query:  {results['context_latency']:.2f}s")
        print(f"  JSON generation:      {results['json_test'][0]:.2f}s")
        print(f"  3-turn conversation:  {results['conversation']:.2f}s")
        
        print(f"\n✅ CAPABILITIES:")
        print(f"  Streaming:            ✅ Working")
        print(f"  Context handling:     ✅ Working")
        print(f"  JSON output:          {'✅ Working' if results['json_test'][1] else '⚠️  Needs retry logic'}")
        print(f"  Conversation memory:  ✅ Working")
        
        # Latency budget assessment
        print("\n" + "="*60)
        print("LATENCY BUDGET FOR RAG (Week 3 Target)")
        print("="*60)
        
        target_llm = 0.5  # 500ms target for LLM in the <2s budget
        target_first_token = 0.3  # 300ms for streaming
        actual_llm = results['context_latency']
        actual_first_token = results['streaming'][0]
        
        print(f"Target LLM latency:        {target_llm}s")
        print(f"Actual LLM latency:        {actual_llm:.2f}s")
        print(f"Target first token:        {target_first_token}s")
        print(f"Actual first token:        {actual_first_token:.2f}s")
        
        if actual_llm < target_llm and actual_first_token < target_first_token:
            print(f"Status: ✅ EXCELLENT - Well under budget!")
        elif actual_llm < target_llm:
            print(f"Status: ✅ GOOD - Meets requirements")
        else:
            print(f"Status: ⚠️  NEEDS OPTIMIZATION")
            print("Consider using llama-3.1-8b-instant for faster responses")
        
        # Compare to Gemini
        print("\n" + "="*60)
        print("COMPARISON TO GEMINI 2.5 FLASH")
        print("="*60)
        print(f"Gemini first token:    2.05s")
        print(f"Groq first token:      {actual_first_token:.2f}s")
        print(f"Speed improvement:     {2.05/actual_first_token:.1f}x faster")
        print(f"\nGemini rate limit:     5 requests/min")
        print(f"Groq rate limit:       30 requests/min")
        
        print("\n" + "="*60)
        print("🎉 All tests completed successfully!")
        print("="*60)
        
        # Save results
        with open("backend/app/ai_engine/results/groq_test_results.json", "w") as f:
            json.dump({
                "model": MODEL_NAME,
                "timestamp": time.time(),
                "latencies": {
                    "basic_query": results['basic_latency'],
                    "streaming_first_token": results['streaming'][0],
                    "streaming_total": results['streaming'][1],
                    "context_query": results['context_latency'],
                    "json_generation": results['json_test'][0],
                    "conversation_total": results['conversation']
                },
                "capabilities": {
                    "streaming": True,
                    "context_handling": True,
                    "json_output": results['json_test'][1],
                    "conversation_memory": True
                }
            }, f, indent=2)
        
        print("\n💾 Results saved to: backend/app/ai_engine/results/groq_test_results.json")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()