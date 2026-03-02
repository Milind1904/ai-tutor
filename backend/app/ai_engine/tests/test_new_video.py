"""
Test script to ingest a new video and query it
"""
import sys
import os
import json
import asyncio

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from ingestion.audio_loader import extract_audio
from ingestion.transcriber import transcribe_audio, save_transcript
from ingestion.embedder import chunk_transcript, store_embeddings
from chains.rag_chain import RAGChain
from voice.orchestrator import VoiceOrchestrator

async def ingest_and_test_video(video_path: str, session_id: str):
    """Complete workflow: ingest video and test Q&A"""
    
    print("="*70)
    print("NEW VIDEO INGESTION & TEST")
    print("="*70)
    
    # Step 1: Extract audio
    print("\n📹 Step 1/4: Extracting audio...")
    audio_path = extract_audio(video_path)
    print(f"✅ Audio: {audio_path}")
    
    # Step 2: Transcribe
    print("\n🎤 Step 2/4: Transcribing...")
    segments = transcribe_audio(audio_path)
    print(f"✅ Transcribed {len(segments)} segments")
    
    # Optional: save transcript
    transcript_path = audio_path.replace(".wav", "_transcript.json")
    save_transcript(segments, transcript_path, format="json")
    
    # Step 3: Chunk and embed
    print("\n📦 Step 3/4: Chunking and embedding...")
    chunks = chunk_transcript(segments)
    store_embeddings(chunks, session_id)
    print(f"✅ Stored {len(chunks)} chunks")
    
    # Step 4: Test with queries
    print("\n💬 Step 4/4: Testing Q&A...")
    
    rag = RAGChain()
    
    test_queries = [
        "What is this video about?",
        "Summarize the main points",
        "What are the key takeaways?"
    ]
    
    for query in test_queries:
        print(f"\nQ: {query}")
        result = rag.generate_answer(query, session_id)
        print(f"A: {result['answer']}")
        print(f"⏱️  {result['total_time']:.2f}s")
    
    print("\n" + "="*70)
    print("✅ Video ingestion and testing complete!")
    print("="*70)
    print(f"\nSession ID: {session_id}")
    print("You can now query this video using RAG or voice!")

if __name__ == "__main__":
    # CHANGE THESE VALUES
    video_path = "sample_data/variables.mp4"
    session_id = "session_new_test_002"
    
    if not os.path.exists(video_path):
        print(f"❌ Video not found: {video_path}")
        print("Please update the video_path variable")
        exit(1)
    
    asyncio.run(ingest_and_test_video(video_path, session_id))