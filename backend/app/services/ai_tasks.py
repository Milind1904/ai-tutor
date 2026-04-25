import os
import logging
import traceback

logger = logging.getLogger(__name__)

def process_video_for_ai(filename: str, file_path: str):
    """
    Triggers the AI Engineer's complete ingestion pipeline.
    Extracts audio, transcribes it, and stores embeddings in ChromaDB.
    Updates Session.transcript_text_id on success so the admin badge flips to "Ready".
    """
    print(f"\n🔄 [AI PIPELINE] Starting transcription for video: {filename}...")

    session_id = filename.split(".")[0]

    try:
        from app.ai_engine.ingestion.audio_loader import extract_audio
        from app.ai_engine.ingestion.transcriber import transcribe_audio
        from app.ai_engine.ingestion.embedder import chunk_transcript, store_embeddings

        # Step 1: Extract audio — skip if .wav already exists
        audio_path = os.path.splitext(file_path)[0] + ".wav"
        if os.path.exists(audio_path):
            print(f"⏩ [AI PIPELINE] WAV already exists, skipping extraction: {audio_path}")
        else:
            audio_path = extract_audio(file_path)

        # Step 2: Transcribe
        segments = transcribe_audio(audio_path)

        # Step 3: Chunk and embed
        chunks = chunk_transcript(segments)

        if not chunks:
            print(f"⚠️ [AI PIPELINE] No speech detected in {filename}. Skipping DB insertion.")
            return

        store_embeddings(chunks, session_id)

        print(f"✅ [AI PIPELINE] Finished processing {filename}! Stored {len(chunks)} chunks.")

        # Mark session as ready in PostgreSQL so admin badge updates
        try:
            from app.database.base import SessionLocal
            from app.db.models import Session
            db = SessionLocal()
            session_row = db.query(Session).filter(Session.video_s3_key == filename).first()
            if session_row:
                session_row.transcript_text_id = session_id
                db.commit()
                print(f"✅ [AI PIPELINE] Session {session_row.id} marked as Ready.")
            db.close()
        except Exception as db_err:
            logger.warning(f"⚠️ [AI PIPELINE] Could not update session status: {db_err}")

    except ImportError as e:
        print(f"⚠️ [AI PIPELINE] Skipped! AI modules are missing or incomplete: {e}")
    except Exception as e:
        logger.error(f"❌ [AI PIPELINE] Failed to process {filename}: {str(e)}\n{traceback.format_exc()}")
