from app.ai_engine.ingestion.embedder import chunk_transcript, store_embeddings

print("⚙️ Initializing dummy database...")

# 1. Mimic the output of an audio transcriber with fake timestamps
dummy_segments = [
    {"text": "Welcome to the AI Tutor system. This is an initialization message.", "start": 0.0, "end": 5.0}
]

# 2. Pass the segments into the chunker
chunks = chunk_transcript(segments=dummy_segments)

# 3. Store the chunks to force ChromaDB to create the collection
store_embeddings(chunks=chunks, session_id="test-session-123")

print("✅ Database successfully initialized!")
