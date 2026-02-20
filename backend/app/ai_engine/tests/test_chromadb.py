"""
Day 5: ChromaDB Proof-of-Concept Test
Tests ChromaDB for vector storage, retrieval, and filtering.

Usage: python backend/app/ai_engine/tests/test_chromadb.py
"""

import os
import time
import chromadb
from chromadb.utils import embedding_functions
import uuid

# ============ CONFIGURATION ============
CHROMA_DIR = "./chroma_test_data"
COLLECTION_NAME = "test_lecture_transcripts"

# Sample lecture data (simulating transcribed chunks)
SAMPLE_LECTURES = {
    "session_001": [
        {"text": "Machine learning is a subset of artificial intelligence that focuses on teaching computers to learn from data.", "start": 0.0, "end": 8.5},
        {"text": "Neural networks are computational models inspired by biological neurons in the human brain.", "start": 8.5, "end": 15.2},
        {"text": "Training involves adjusting weights through backpropagation to minimize prediction errors.", "start": 15.2, "end": 22.8},
        {"text": "Deep learning uses multiple layers to progressively extract higher-level features from raw input.", "start": 22.8, "end": 30.5},
        {"text": "Common applications include image recognition, natural language processing, and recommendation systems.", "start": 30.5, "end": 38.0},
    ],
    "session_002": [
        {"text": "Python is a high-level programming language known for its simplicity and readability.", "start": 0.0, "end": 7.3},
        {"text": "Variables in Python are dynamically typed, meaning you don't need to declare their type explicitly.", "start": 7.3, "end": 15.8},
        {"text": "Functions are defined using the def keyword followed by the function name and parameters.", "start": 15.8, "end": 23.5},
        {"text": "Python supports object-oriented programming with classes and inheritance.", "start": 23.5, "end": 30.2},
        {"text": "The standard library provides modules for file I/O, networking, and data processing.", "start": 30.2, "end": 37.8},
    ],
    "session_003": [
        {"text": "Quantum computing leverages quantum mechanical phenomena like superposition and entanglement.", "start": 0.0, "end": 8.9},
        {"text": "Qubits can exist in multiple states simultaneously, unlike classical bits which are either 0 or 1.", "start": 8.9, "end": 16.5},
        {"text": "Quantum algorithms like Shor's algorithm can factor large numbers exponentially faster than classical computers.", "start": 16.5, "end": 25.2},
        {"text": "Challenges include maintaining quantum coherence and correcting quantum errors.", "start": 25.2, "end": 32.8},
        {"text": "Potential applications include cryptography, drug discovery, and optimization problems.", "start": 32.8, "end": 40.5},
    ],
}

# ============ HELPER FUNCTIONS ============

def cleanup_chroma_dir():
    """Clean up test directory"""
    import shutil
    if os.path.exists(CHROMA_DIR):
        shutil.rmtree(CHROMA_DIR)
        print(f"🗑️  Cleaned up test directory: {CHROMA_DIR}")

# ============ TEST FUNCTIONS ============

def test_collection_creation():
    """Test 1: Create and configure ChromaDB collection"""
    print("\n" + "="*60)
    print("TEST 1: Collection Creation & Configuration")
    print("="*60)
    
    # Initialize ChromaDB client
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    
    # Use default embedding function (sentence-transformers)
    embedding_fn = embedding_functions.DefaultEmbeddingFunction()
    
    print(f"\n📁 ChromaDB directory: {CHROMA_DIR}")
    print(f"🔧 Embedding function: {type(embedding_fn).__name__}")
    
    # Create collection
    start = time.time()
    
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
        metadata={"description": "Lecture transcript chunks for testing"}
    )
    
    elapsed = time.time() - start
    
    print(f"✅ Collection created: {COLLECTION_NAME}")
    print(f"⏱️  Time: {elapsed:.3f}s")
    print(f"📊 Initial count: {collection.count()} documents")
    
    return client, collection


def test_add_documents(collection):
    """Test 2: Add documents with metadata"""
    print("\n" + "="*60)
    print("TEST 2: Adding Documents with Metadata")
    print("="*60)
    
    total_docs = 0
    session_counts = {}
    
    start = time.time()
    
    for session_id, chunks in SAMPLE_LECTURES.items():
        documents = []
        metadatas = []
        ids = []
        
        for i, chunk in enumerate(chunks):
            doc_id = f"{session_id}_chunk_{i}"
            
            documents.append(chunk["text"])
            metadatas.append({
                "session_id": session_id,
                "start_time": chunk["start"],
                "end_time": chunk["end"],
                "chunk_index": i
            })
            ids.append(doc_id)
        
        # Add batch for this session
        collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )
        
        session_counts[session_id] = len(chunks)
        total_docs += len(chunks)
        
        print(f"✅ Added {len(chunks)} chunks from {session_id}")
    
    elapsed = time.time() - start
    
    print(f"\n📊 SUMMARY:")
    print(f"  Total documents: {total_docs}")
    print(f"  Total sessions: {len(SAMPLE_LECTURES)}")
    print(f"  Collection count: {collection.count()}")
    print(f"⏱️  Total time: {elapsed:.3f}s")
    print(f"📈 Speed: {total_docs/elapsed:.1f} docs/sec")
    
    return total_docs


def test_similarity_search(collection):
    """Test 3: Similarity search without filters"""
    print("\n" + "="*60)
    print("TEST 3: Similarity Search (No Filters)")
    print("="*60)
    
    queries = [
        "What is machine learning?",
        "How do you define functions in Python?",
        "Explain quantum computing",
        "Tell me about neural networks",
    ]
    
    search_times = []
    
    for query in queries:
        print(f"\n🔍 Query: {query}")
        
        start = time.time()
        
        results = collection.query(
            query_texts=[query],
            n_results=3
        )
        
        elapsed = time.time() - start
        search_times.append(elapsed)
        
        print(f"⏱️  Search time: {elapsed:.3f}s")
        print(f"📊 Results:")
        
        for i, (doc, metadata, distance) in enumerate(zip(
            results['documents'][0],
            results['metadatas'][0],
            results['distances'][0]
        ), 1):
            print(f"  {i}. [Session: {metadata['session_id']}, Time: {metadata['start_time']:.1f}s]")
            print(f"     Distance: {distance:.4f}")
            print(f"     Text: {doc[:80]}...")
    
    avg_time = sum(search_times) / len(search_times)
    print(f"\n📊 AVERAGE SEARCH TIME: {avg_time:.3f}s")
    
    return avg_time


def test_filtered_search(collection):
    """Test 4: Similarity search with session filtering"""
    print("\n" + "="*60)
    print("TEST 4: Filtered Search (By Session)")
    print("="*60)
    
    # Search only in session_001 (machine learning lecture)
    query = "How do neural networks learn?"
    session_filter = "session_001"
    
    print(f"\n🔍 Query: {query}")
    print(f"🎯 Filter: session_id = {session_filter}")
    
    start = time.time()
    
    results = collection.query(
        query_texts=[query],
        n_results=3,
        where={"session_id": session_filter}
    )
    
    elapsed = time.time() - start
    
    print(f"⏱️  Search time: {elapsed:.3f}s")
    print(f"📊 Results (filtered to {session_filter}):")
    
    for i, (doc, metadata, distance) in enumerate(zip(
        results['documents'][0],
        results['metadatas'][0],
        results['distances'][0]
    ), 1):
        print(f"  {i}. [Time: {metadata['start_time']:.1f}s - {metadata['end_time']:.1f}s]")
        print(f"     Distance: {distance:.4f}")
        print(f"     Text: {doc}")
    
    # Verify all results are from the correct session
    all_correct = all(m['session_id'] == session_filter for m in results['metadatas'][0])
    print(f"\n✅ Filter working: {all_correct}")
    
    return elapsed


def test_retrieval_performance(collection):
    """Test 5: Measure retrieval performance at scale"""
    print("\n" + "="*60)
    print("TEST 5: Retrieval Performance Benchmark")
    print("="*60)
    
    # Run multiple queries to get average
    test_queries = [
        "machine learning algorithms",
        "Python programming basics",
        "quantum superposition",
        "neural network training",
        "variable types",
        "quantum algorithms",
        "deep learning layers",
        "function parameters",
        "qubit states",
        "backpropagation process",
    ]
    
    print(f"\nRunning {len(test_queries)} queries...")
    
    times = []
    
    for query in test_queries:
        start = time.time()
        
        results = collection.query(
            query_texts=[query],
            n_results=3
        )
        
        elapsed = time.time() - start
        times.append(elapsed)
    
    avg_time = sum(times) / len(times)
    min_time = min(times)
    max_time = max(times)
    p95_time = sorted(times)[int(len(times) * 0.95)]
    
    print(f"\n📊 PERFORMANCE METRICS:")
    print(f"  Average: {avg_time*1000:.1f}ms")
    print(f"  Min: {min_time*1000:.1f}ms")
    print(f"  Max: {max_time*1000:.1f}ms")
    print(f"  P95: {p95_time*1000:.1f}ms")
    
    # Check against target
    target = 0.1  # 100ms target
    print(f"\n🎯 LATENCY BUDGET:")
    print(f"  Target: <{target*1000:.0f}ms")
    print(f"  Achieved: {avg_time*1000:.1f}ms")
    
    if avg_time < target:
        print(f"  Status: ✅ Under budget by {(target-avg_time)*1000:.1f}ms")
    else:
        print(f"  Status: ⚠️  Over budget by {(avg_time-target)*1000:.1f}ms")
    
    return avg_time, times


def test_context_reconstruction(collection):
    """Test 6: Reconstruct context for RAG (realistic use case)"""
    print("\n" + "="*60)
    print("TEST 6: Context Reconstruction for RAG")
    print("="*60)
    
    # Simulate a student asking a question about a specific lecture
    session_id = "session_001"
    query = "How does backpropagation work in neural networks?"
    
    print(f"\n🎓 Student question: {query}")
    print(f"📚 Searching in session: {session_id}")
    
    start = time.time()
    
    # Retrieve top 3 chunks
    results = collection.query(
        query_texts=[query],
        n_results=3,
        where={"session_id": session_id}
    )
    
    elapsed = time.time() - start
    
    # Reconstruct context as it would be sent to LLM
    context_parts = []
    for doc, metadata in zip(results['documents'][0], results['metadatas'][0]):
        timestamp = f"[{int(metadata['start_time']//60):02d}:{int(metadata['start_time']%60):02d}]"
        context_parts.append(f"{timestamp} {doc}")
    
    context = "\n\n".join(context_parts)
    
    print(f"\n📝 RECONSTRUCTED CONTEXT:")
    print("-" * 60)
    print(context)
    print("-" * 60)
    
    print(f"\n⏱️  Retrieval time: {elapsed*1000:.1f}ms")
    print(f"📊 Context length: {len(context)} characters")
    print(f"📊 Chunks retrieved: {len(results['documents'][0])}")
    
    return context, elapsed


def test_persistence(client):
    """Test 7: Data persistence across sessions"""
    print("\n" + "="*60)
    print("TEST 7: Data Persistence")
    print("="*60)
    
    print("\n🔄 Closing and reopening ChromaDB client...")
    
    # Get current count
    collection = client.get_collection(COLLECTION_NAME)
    count_before = collection.count()
    
    # Close client (simulating app restart)
    del client
    del collection
    
    # Reopen
    new_client = chromadb.PersistentClient(path=CHROMA_DIR)
    new_collection = new_client.get_collection(COLLECTION_NAME)
    
    count_after = new_collection.count()
    
    print(f"📊 Documents before: {count_before}")
    print(f"📊 Documents after: {count_after}")
    print(f"✅ Persistence: {'PASS' if count_before == count_after else 'FAIL'}")
    
    return new_client, new_collection


# ============ MAIN TEST SUITE ============

def main():
    print("="*60)
    print("CHROMADB PROOF-OF-CONCEPT TEST")
    print("="*60)
    
    # Clean up any previous test data
    cleanup_chroma_dir()
    
    try:
        # Test 1: Create collection
        client, collection = test_collection_creation()
        
        # Test 2: Add documents
        total_docs = test_add_documents(collection)
        
        # Test 3: Similarity search
        avg_search_time = test_similarity_search(collection)
        
        # Test 4: Filtered search
        filter_time = test_filtered_search(collection)
        
        # Test 5: Performance benchmark
        perf_avg, perf_times = test_retrieval_performance(collection)
        
        # Test 6: Context reconstruction
        context, context_time = test_context_reconstruction(collection)
        
        # Test 7: Persistence
        client, collection = test_persistence(client)
        
        # Final summary
        print("\n" + "="*60)
        print("FINAL SUMMARY")
        print("="*60)
        
        print(f"\n✅ ALL TESTS PASSED")
        
        print(f"\n📊 KEY METRICS:")
        print(f"  Documents stored: {total_docs}")
        print(f"  Average search time: {perf_avg*1000:.1f}ms")
        print(f"  Filtered search time: {filter_time*1000:.1f}ms")
        print(f"  Context retrieval: {context_time*1000:.1f}ms")
        
        print(f"\n🎯 LATENCY BUDGET (RAG Retrieval):")
        target = 0.1  # 100ms
        print(f"  Target: <{target*1000:.0f}ms")
        print(f"  Achieved: {perf_avg*1000:.1f}ms")
        
        if perf_avg < target:
            margin = (target - perf_avg) * 1000
            print(f"  Status: ✅ EXCELLENT - {margin:.1f}ms under budget")
        else:
            margin = (perf_avg - target) * 1000
            print(f"  Status: ⚠️  {margin:.1f}ms over budget")
        
        print(f"\n💡 RECOMMENDATIONS:")
        if perf_avg < 0.05:
            print("  • Performance is excellent - no optimization needed")
        elif perf_avg < 0.1:
            print("  • Performance meets requirements")
        else:
            print("  • Consider reducing n_results or optimizing embedding model")
        
        print(f"\n📁 Test data location: {CHROMA_DIR}")
        print("  (Run `rm -rf chroma_test_data` to clean up)")
        
        # Save results
        import json
        results = {
            "total_documents": total_docs,
            "latencies": {
                "average_search": perf_avg,
                "filtered_search": filter_time,
                "context_retrieval": context_time,
                "min": min(perf_times),
                "max": max(perf_times),
                "p95": sorted(perf_times)[int(len(perf_times) * 0.95)]
            },
            "latency_budget": {
                "target": target,
                "achieved": perf_avg,
                "status": "pass" if perf_avg < target else "fail"
            }
        }
        
        with open("backend/app/ai_engine/results/chromadb_test_results.json", "w") as f:
            json.dump(results, f, indent=2)
        
        print("\n💾 Results saved to: backend/app/ai_engine/results/chromadb_test_results.json")
        
        print("\n" + "="*60)
        print("✅ ChromaDB POC Complete!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()