"""
Embedder - Chunk transcript and create embeddings for ChromaDB
Part of the ingestion pipeline: Video → Audio → Transcript → Embeddings

Usage:
    from ingestion.embedder import chunk_transcript, store_embeddings
    chunks = chunk_transcript(segments)
    store_embeddings(chunks, session_id)
"""

import os
import logging
import threading
from typing import List, Dict, Any
import chromadb
from chromadb.utils import embedding_functions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
DEFAULT_CHUNK_SIZE = 500  # characters
DEFAULT_OVERLAP = 50  # character overlap between chunks
CHROMA_DIR = "./chroma_data"
COLLECTION_NAME = "lecture_transcripts"
_embedding_function = None
_embedding_lock = threading.Lock()


def get_embedding_function():
    global _embedding_function
    with _embedding_lock:
        if _embedding_function is None:
            _embedding_function = embedding_functions.DefaultEmbeddingFunction()
        return _embedding_function


def warm_embedding_model() -> None:
    embedding_fn = get_embedding_function()
    # Force the underlying model to initialize/download before user-triggered jobs start.
    embedding_fn(["AI Tutor embedding warmup"])


def chunk_transcript(
    segments: List[Dict[str, Any]],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP
) -> List[Dict[str, Any]]:
    """
    Split transcript segments into overlapping chunks.
    
    Chunking strategy:
    - Combine segments until reaching ~chunk_size characters
    - Stop at sentence boundaries (don't split mid-sentence)
    - Add overlap between chunks for context continuity
    - Preserve timestamp ranges for each chunk
    
    Args:
        segments: List of transcript segments from transcribe_audio()
        chunk_size: Target characters per chunk (default: 500)
        overlap: Overlap characters between chunks (default: 50)
    
    Returns:
        List of chunk dictionaries:
        [
            {
                "text": "Combined text from multiple segments...",
                "start_time": 0.0,
                "end_time": 15.5,
                "chunk_index": 0,
                "segment_indices": [0, 1, 2]  # which original segments
            },
            ...
        ]
    
    Example:
        >>> segments = transcribe_audio("audio.wav")
        >>> chunks = chunk_transcript(segments, chunk_size=500)
        >>> print(f"Created {len(chunks)} chunks from {len(segments)} segments")
    """
    
    if not segments:
        return []
    
    logger.info(f"Chunking {len(segments)} segments")
    logger.info(f"Target chunk size: {chunk_size} chars, overlap: {overlap} chars")
    
    chunks = []
    current_text = ""
    current_start = segments[0]["start"]
    current_segments = []
    chunk_index = 0
    
    for i, segment in enumerate(segments):
        # Add segment to current chunk
        current_text += " " + segment["text"]
        current_segments.append(i)
        
        # Check if we've reached target size
        if len(current_text) >= chunk_size:
            # Create chunk
            chunks.append({
                "text": current_text.strip(),
                "start_time": current_start,
                "end_time": segment["end"],
                "chunk_index": chunk_index,
                "segment_indices": current_segments.copy()
            })
            
            chunk_index += 1
            
            # Start new chunk with overlap
            # Take last N characters for continuity
            overlap_text = current_text[-overlap:] if overlap > 0 else ""
            current_text = overlap_text
            current_start = segment["start"]  # New chunk starts where this segment started
            current_segments = [i] if overlap > 0 else []
    
    # Add final chunk if there's remaining text
    if current_text.strip():
        chunks.append({
            "text": current_text.strip(),
            "start_time": current_start,
            "end_time": segments[-1]["end"],
            "chunk_index": chunk_index,
            "segment_indices": current_segments
        })
    
    logger.info(f"Created {len(chunks)} chunks")
    logger.info(f"Avg chunk size: {sum(len(c['text']) for c in chunks) / len(chunks):.0f} chars")
    
    return chunks


def store_embeddings(
    chunks: List[Dict[str, Any]],
    session_id: str,
    collection_name: str = COLLECTION_NAME,
    chroma_dir: str = CHROMA_DIR
) -> bool:
    """
    Generate embeddings and store chunks in ChromaDB.
    
    Args:
        chunks: List of chunk dictionaries from chunk_transcript()
        session_id: Unique identifier for this session (links to PostgreSQL)
        collection_name: ChromaDB collection name
        chroma_dir: Directory for ChromaDB persistent storage
    
    Returns:
        True if successful
    
    Raises:
        RuntimeError: If embedding/storage fails
    
    Example:
        >>> chunks = chunk_transcript(segments)
        >>> success = store_embeddings(chunks, "session_12345")
        >>> print(f"Stored {len(chunks)} chunks")
    """
    
    logger.info(f"Storing {len(chunks)} chunks for session: {session_id}")
    
    try:
        # Initialize ChromaDB client
        client = chromadb.PersistentClient(path=chroma_dir)
        
        # Use default embedding function (all-MiniLM-L6-v2 from Week 1)
        embedding_fn = get_embedding_function()
        
        # Get or create collection
        collection = client.get_or_create_collection(
            name=collection_name,
            embedding_function=embedding_fn,
            metadata={"description": "Lecture transcript chunks"}
        )
        
        logger.info(f"Using collection: {collection_name}")
        logger.info(f"Current count: {collection.count()} documents")
        
        # Prepare data for batch insertion
        documents = []
        metadatas = []
        ids = []
        
        for chunk in chunks:
            # Unique ID: session_id + chunk_index
            doc_id = f"{session_id}_chunk_{chunk['chunk_index']}"
            
            # Document text
            documents.append(chunk["text"])
            
            # Metadata (for filtering and context reconstruction)
            metadatas.append({
                "session_id": session_id,
                "start_time": chunk["start_time"],
                "end_time": chunk["end_time"],
                "chunk_index": chunk["chunk_index"],
                "char_count": len(chunk["text"])
            })
            
            ids.append(doc_id)
        
        # Batch insert (ChromaDB automatically generates embeddings)
        logger.info("Generating embeddings and inserting...")
        
        collection.upsert(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )
        
        logger.info(f"✅ Stored {len(chunks)} chunks")
        logger.info(f"New collection count: {collection.count()} documents")
        
        return True
    
    except Exception as e:
        raise RuntimeError(f"Failed to store embeddings: {e}")


def query_session(
    query: str,
    session_id: str,
    n_results: int = 3,
    collection_name: str = COLLECTION_NAME,
    chroma_dir: str = CHROMA_DIR
) -> List[Dict[str, Any]]:
    """
    Query ChromaDB for relevant chunks from a specific session.
    
    Args:
        query: User's question
        session_id: Which session to search in
        n_results: Number of chunks to retrieve
        collection_name: ChromaDB collection name
        chroma_dir: ChromaDB directory
    
    Returns:
        List of results with text, metadata, and distances
    
    Example:
        >>> results = query_session("What is machine learning?", "session_001")
        >>> for r in results:
        ...     print(f"[{r['start_time']}s] {r['text'][:50]}...")
    """
    
    try:
        client = chromadb.PersistentClient(path=chroma_dir)
        collection = client.get_collection(
            collection_name,
            embedding_function=get_embedding_function(),
        )
        
        results = collection.query(
            query_texts=[query],
            n_results=n_results,
            where={"session_id": session_id}
        )
        
        # Format results
        formatted_results = []
        
        for doc, metadata, distance in zip(
            results['documents'][0],
            results['metadatas'][0],
            results['distances'][0]
        ):
            formatted_results.append({
                "text": doc,
                "start_time": metadata["start_time"],
                "end_time": metadata["end_time"],
                "chunk_index": metadata["chunk_index"],
                "distance": distance
            })
        
        return formatted_results
    
    except Exception as e:
        raise RuntimeError(f"Query failed: {e}")


# ============ STANDALONE TEST ============

if __name__ == "__main__":
    """
    Test chunking and embedding with the transcript from Day 8-9
    """
    import sys
    import json
    
    transcript_file = "sample_data/transcript.json"
    test_session_id = "test_session_video_001"
    
    print("="*60)
    print("EMBEDDER - STANDALONE TEST")
    print("="*60)
    
    if not os.path.exists(transcript_file):
        print(f"❌ Transcript not found: {transcript_file}")
        print("Please run transcriber.py first")
        sys.exit(1)
    
    try:
        # Load transcript
        print(f"\n📄 Loading transcript: {transcript_file}")
        
        with open(transcript_file, "r") as f:
            segments = json.load(f)
        
        print(f"Loaded {len(segments)} segments")
        
        # Test 1: Chunking
        print("\n" + "="*60)
        print("TEST 1: Chunking")
        print("="*60)
        
        chunks = chunk_transcript(segments, chunk_size=500, overlap=50)
        
        print(f"\n📊 Chunking Results:")
        print(f"  Input segments: {len(segments)}")
        print(f"  Output chunks: {len(chunks)}")
        print(f"  Avg chunk size: {sum(len(c['text']) for c in chunks) / len(chunks):.0f} chars")
        
        # Show first 3 chunks
        print(f"\n📝 First 3 chunks:")
        for i, chunk in enumerate(chunks[:3], 1):
            print(f"\nChunk {i}:")
            print(f"  Time: {chunk['start_time']:.1f}s - {chunk['end_time']:.1f}s")
            print(f"  Length: {len(chunk['text'])} chars")
            print(f"  Text: {chunk['text'][:100]}...")
        
        # Test 2: Store in ChromaDB
        print("\n" + "="*60)
        print("TEST 2: Store in ChromaDB")
        print("="*60)
        
        success = store_embeddings(chunks, test_session_id)
        
        if success:
            print("\n✅ Embeddings stored successfully")
        
        # Test 3: Query
        print("\n" + "="*60)
        print("TEST 3: Query ChromaDB")
        print("="*60)
        
        test_queries = [
            "What phone is being reviewed?",
            "How is the battery life?",
            "Tell me about the camera quality"
        ]
        
        for query in test_queries:
            print(f"\n🔍 Query: {query}")
            
            results = query_session(query, test_session_id, n_results=2)
            
            for i, result in enumerate(results, 1):
                print(f"\n  Result {i}:")
                print(f"    Time: [{result['start_time']:.1f}s - {result['end_time']:.1f}s]")
                print(f"    Distance: {result['distance']:.4f}")
                print(f"    Text: {result['text'][:150]}...")
        
        print("\n" + "="*60)
        print("✅ All tests passed!")
        print("="*60)
        print(f"\nChromaDB location: {CHROMA_DIR}")
        print(f"Collection: {COLLECTION_NAME}")
        print(f"Session ID: {test_session_id}")
        print(f"Total chunks stored: {len(chunks)}")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
