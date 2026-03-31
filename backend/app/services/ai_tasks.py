import logging

logger = logging.getLogger(__name__)

def process_video_for_ai(filename: str, file_path: str):
    """
    Triggers the AI Engineer's complete ingestion pipeline.
    Extracts audio, transcribes it, and stores embeddings in ChromaDB.
    """
    print(f"\n🔄 [AI PIPELINE] Starting transcription for video: {filename}...")
    
    # We use the filename (without extension) as the session_id to link it in ChromaDB
    session_id = filename.split(".")[0]
    
    try:
        # LAZY IMPORT: We import these here so they don't crash the main server on startup
        from app.ai_engine.ingestion.audio_loader import extract_audio
        from app.ai_engine.ingestion.transcriber import transcribe_audio
        from app.ai_engine.ingestion.embedder import chunk_transcript, store_embeddings
        
        # Step 1: Extract audio
        audio_path = extract_audio(file_path)
        
        # Step 2: Transcribe using faster-whisper
        segments = transcribe_audio(audio_path)
        
        # Step 3: Chunk and embed into Vector DB
        chunks = chunk_transcript(segments)
        
        # 🛡️ THE SAFETY CHECK: Did we actually get any text?
        if not chunks:
            print(f"⚠️ [AI PIPELINE] No speech detected in {filename}. Skipping DB insertion.")
            return  # Exit the function cleanly!
            
        store_embeddings(chunks, session_id)
        
        print(f"✅ [AI PIPELINE] Finished processing {filename}! Stored {len(chunks)} chunks.")
        
    except ImportError as e:
        print(f"⚠️ [AI PIPELINE] Skipped! AI modules are missing or incomplete: {e}")
    except Exception as e:
        logger.error(f"❌ [AI PIPELINE] Failed to process {filename}: {str(e)}")