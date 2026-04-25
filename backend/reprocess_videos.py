"""
Re-run transcription + embedding for sessions that have no ChromaDB data.
Run from the backend/ directory:
    python reprocess_videos.py
"""
import os
import sys

import chromadb
from app.database.base import SessionLocal
from app.db.models import Session

CHROMA_DIR = "./chroma_data"
COLLECTION_NAME = "lecture_transcripts"
UPLOAD_DIR = "uploads/videos"


def get_processed_session_ids() -> set:
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    try:
        col = client.get_collection(COLLECTION_NAME)
        result = col.get(include=["metadatas"])
        return {m["session_id"] for m in result["metadatas"]}
    except Exception:
        return set()


def main():
    processed = get_processed_session_ids()
    print(f"ChromaDB already has embeddings for: {processed}\n")

    db = SessionLocal()
    sessions = db.query(Session).all()
    db.close()

    pending = [s for s in sessions if s.video_s3_key and s.video_s3_key.split(".")[0] not in processed]

    if not pending:
        print("All sessions are already processed. Nothing to do.")
        return

    print(f"Found {len(pending)} unprocessed session(s):\n")
    for s in pending:
        video_id = s.video_s3_key.split(".")[0]
        wav = os.path.join(UPLOAD_DIR, f"{video_id}.wav")
        mp4 = os.path.join(UPLOAD_DIR, s.video_s3_key)
        print(f"  Session {s.id}")
        print(f"    video : {s.video_s3_key}")
        print(f"    wav   : {'✅ exists' if os.path.exists(wav) else '❌ missing'}")
        print(f"    mp4   : {'✅ exists' if os.path.exists(mp4) else '❌ missing'}")

    print("\nStarting re-processing (this may take a long time for large videos)...\n")

    from app.services.ai_tasks import process_video_for_ai
    for s in pending:
        mp4 = os.path.join(UPLOAD_DIR, s.video_s3_key)
        if not os.path.exists(mp4):
            print(f"❌ Skipping {s.video_s3_key} — MP4 not found on disk")
            continue
        process_video_for_ai(s.video_s3_key, mp4)


if __name__ == "__main__":
    main()
