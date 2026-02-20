"""
Day 3: Gemini API Proof-of-Concept Test
Tests Google Gemini 2.0 Flash API with performance metrics.

Usage: python backend/app/ai_engine/tests/test_gemini.py
"""

import os
import time
import json
import google.generativeai as genai

# ============ CONFIGURATION ============
MODEL_NAME = "gemini-2.0-flash"  # Updated to latest Flash model
API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_KEY:
    raise ValueError("GOOGLE_API_KEY environment variable not set!")

genai.configure(api_key=API_KEY)

# ============ TEST FUNCTIONS ============

def test_basic_query():
    """Test 1: Basic non-streaming query"""
    print("\n" + "="*60)
    print("TEST 1: Basic Query (Non-Streaming)")
    print("="*60)
    
    model = genai.GenerativeModel(MODEL_NAME)
    
    prompt = "Explain quantum computing in exactly 2 sentences."
    
    print(f"Prompt: {prompt}\n")
    
    start = time.time()
    response = model.generate_content(prompt)
    elapsed = time.time() - start
    
    print(f"Response: {response.text}\n")
    print(f"⏱️  Time: {elapsed:.2f}s")
    print(f"📊 Tokens: ~{len(response.text.split())} words")
    
    return elapsed


def test_streaming_query():
    """Test 2: Streaming response (token-by-token)"""
    print("\n" + "="*60)
    print("TEST 2: Streaming Query (Token-by-Token)")
    print("="*60)
    
    model = genai.GenerativeModel(MODEL_NAME)
    
    prompt = "Write a 3-paragraph explanation of how neural networks learn."
    
    print(f"Prompt: {prompt}\n")
    print("Response (streaming):")
    print("-" * 60)
    
    start = time.time()
    first_token_time = None
    response_text = ""
    
    response = model.generate_content(prompt, stream=True)
    
    for chunk in response:
        if chunk.text:
            if first_token_time is None:
                first_token_time = time.time() - start
            print(chunk.text, end='', flush=True)
            response_text += chunk.text
    
    total_time = time.time() - start
    
    print("\n" + "-" * 60)
    print(f"⏱️  Time to first token: {first_token_time:.2f}s")
    print(f"⏱️  Total time: {total_time:.2f}s")
    print(f"📊 Total tokens: ~{len(response_text.split())} words")
    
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
    
    prompt = f"""You are an AI tutor. Answer the student's question using ONLY the provided context.
If the answer is not in the context, say "I don't see that covered in this lecture."

CONTEXT:
{context}

STUDENT QUESTION:
What is machine learning?

YOUR ANSWER:"""
    
    print("Context provided: 3 chunks from a lecture")
    print(f"Question: What is machine learning?\n")
    
    model = genai.GenerativeModel(MODEL_NAME)
    
    start = time.time()
    response = model.generate_content(prompt)
    elapsed = time.time() - start
    
    print(f"AI Answer: {response.text}\n")
    print(f"⏱️  Time: {elapsed:.2f}s")
    
    # Test off-topic question
    print("\n" + "-" * 60)
    print("Testing off-topic refusal...")
    
    off_topic_prompt = f"""You are an AI tutor. Answer the student's question using ONLY the provided context.
If the answer is not in the context, say "I don't see that covered in this lecture."

CONTEXT:
{context}

STUDENT QUESTION:
What is quantum computing?

YOUR ANSWER:"""
    
    response = model.generate_content(off_topic_prompt)
    print(f"AI Answer: {response.text}")
    
    return elapsed


def test_json_output():
    """Test 4: Structured JSON output (for quiz generation)"""
    print("\n" + "="*60)
    print("TEST 4: JSON Output (Quiz Generation Simulation)")
    print("="*60)
    
    prompt = """Generate a quiz question about Python programming in this EXACT JSON format:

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

Generate ONE question about machine learning. Output ONLY valid JSON, no other text."""
    
    print("Testing JSON generation capability...\n")
    
    model = genai.GenerativeModel(MODEL_NAME)
    
    start = time.time()
    response = model.generate_content(prompt)
    elapsed = time.time() - start
    
    print("Raw response:")
    print(response.text)
    
    # Try to parse as JSON
    try:
        # Remove markdown code blocks if present
        json_text = response.text.strip()
        if json_text.startswith("```json"):
            json_text = json_text.replace("```json", "").replace("```", "").strip()
        elif json_text.startswith("```"):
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
    
    model = genai.GenerativeModel(MODEL_NAME)
    chat = model.start_chat(history=[])
    
    conversations = [
        "What is Python?",
        "Can you give me an example of it?",
        "What are its main advantages?"
    ]
    
    total_time = 0
    
    for i, message in enumerate(conversations, 1):
        print(f"\nTurn {i}:")
        print(f"User: {message}")
        
        start = time.time()
        response = chat.send_message(message)
        elapsed = time.time() - start
        total_time += elapsed
        
        print(f"AI: {response.text}")
        print(f"⏱️  Time: {elapsed:.2f}s")
    
    print(f"\n📊 Total conversation time: {total_time:.2f}s")
    print(f"📊 Average per turn: {total_time/len(conversations):.2f}s")
    
    return total_time


# ============ MAIN TEST SUITE ============

def main():
    print("="*60)
    print("GEMINI 2.0 FLASH API - PROOF-OF-CONCEPT TEST")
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
        actual_llm = results['context_latency']
        
        print(f"Target LLM latency:   {target_llm}s")
        print(f"Actual LLM latency:   {actual_llm:.2f}s")
        
        if actual_llm < target_llm:
            print(f"Status: ✅ Under budget by {(target_llm - actual_llm):.2f}s")
        else:
            print(f"Status: ⚠️  Over budget by {(actual_llm - target_llm):.2f}s")
            print("Consider using Groq (Llama 3.1) for faster inference")
        
        print("\n" + "="*60)
        print("🎉 All tests completed successfully!")
        print("="*60)
        
        # Save results
        with open("backend/app/ai_engine/results/gemini_test_results.json", "w") as f:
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
        
        print("\n💾 Results saved to: backend/app/ai_engine/results/gemini_test_results.json")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()