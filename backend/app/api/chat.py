import json
import base64
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from sqlalchemy.orm import Session

from app.ai_engine.chains.rag_chain import RAGChain
from app.ai_engine.voice.stt import transcribe_audio_stream
from app.ai_engine.voice.tts import text_to_speech_stream
from app.db import models as db_models
from app.db.models import ChatHistory

from app.api.deps import get_current_user, get_db

router = APIRouter()
rag_engine = RAGChain()


async def _tts_or_empty(sentence: str) -> str:
    """Generate TTS for a sentence and return base64, or '' on failure."""
    try:
        audio_bytes = await text_to_speech_stream(sentence)
        return base64.b64encode(audio_bytes).decode("utf-8") if audio_bytes else ""
    except Exception as tts_err:
        print(f"⚠️ TTS Error: {tts_err}")
        return ""


# ── HTTP: chat history ─────────────────────────────────────────────────────────

@router.get("/history/{session_id}")
async def get_chat_history(
    session_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Return all chat messages for this user+session, oldest first."""
    rows = (
        db.query(ChatHistory)
        .filter(
            ChatHistory.session_id == session_id,
            ChatHistory.user_id == current_user.id,
        )
        .order_by(ChatHistory.timestamp)
        .all()
    )
    return [
        {
            "sender": r.sender,
            "message_content": r.message_content,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
        }
        for r in rows
    ]


@router.delete("/history/{session_id}")
async def delete_chat_history(
    session_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete all chat messages for the current user in this session."""
    db.query(ChatHistory).filter(
        ChatHistory.session_id == session_id,
        ChatHistory.user_id == current_user.id,
    ).delete(synchronize_session=False)
    db.commit()
    return {"message": "Chat history cleared."}


# ── WebSocket: real-time chat ──────────────────────────────────────────────────

@router.websocket("/{session_id}")
async def websocket_chat(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(...),
    db: Session = Depends(get_db)
):
    try:
        user = get_current_user(token=token, db=db)
    except Exception as e:
        print(f"⚠️ WebSocket Auth Failed: {e}")
        await websocket.close(code=1008)
        return

    await websocket.accept()

    # Derive the ChromaDB session ID from the video filename stored on the session row.
    # The AI pipeline stores embeddings under  video_s3_key.split(".")[0]  (filename without
    # extension), which is different from the database session UUID in the URL.
    session_record = db.query(db_models.Session).filter(
        db_models.Session.id == session_id
    ).first()
    chroma_session_id = (
        session_record.video_s3_key.split(".")[0]
        if session_record and session_record.video_s3_key
        else session_id
    )
    print(f"🔗 User {user.id} | DB session {session_id} | ChromaDB key {chroma_session_id}")

    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break

            user_text = ""

            if "bytes" in message:
                raw_text = await asyncio.to_thread(transcribe_audio_stream, message["bytes"])
                if raw_text:
                    clean = raw_text.strip()
                    if clean not in ("", ".", "...", " ."):
                        user_text = clean

            elif "text" in message:
                raw = message["text"].strip()
                try:
                    payload = json.loads(raw)
                    user_text = payload.get("content", raw).strip()
                except (json.JSONDecodeError, AttributeError):
                    user_text = raw

            if not user_text:
                await websocket.send_json({
                    "type": "audio_response",
                    "text": "I didn't quite catch that. Could you repeat?",
                    "audio_chunk": ""
                })
                await websocket.send_json({"type": "text_done"})
                await websocket.send_json({"type": "done"})
                continue

            # Persist user message
            db.add(ChatHistory(
                user_id=user.id,
                session_id=session_id,
                message_content=user_text,
                sender="user"
            ))

            current_sentence = ""
            tts_tasks: list[asyncio.Task] = []
            all_sentences: list[str] = []

            def _iter_tokens(q=user_text, sid=chroma_session_id):
                return list(rag_engine.generate_answer_streaming(q, sid))

            tokens = await asyncio.to_thread(_iter_tokens)

            for token_text in tokens:
                current_sentence += token_text

                if any(p in token_text for p in (".", "!", "?")):
                    sentence = current_sentence.strip()
                    current_sentence = ""
                    if not sentence:
                        continue
                    all_sentences.append(sentence)
                    await websocket.send_json({
                        "type": "audio_response", "text": sentence, "audio_chunk": ""
                    })
                    tts_tasks.append(asyncio.create_task(_tts_or_empty(sentence)))

            if current_sentence.strip():
                sentence = current_sentence.strip()
                all_sentences.append(sentence)
                await websocket.send_json({
                    "type": "audio_response", "text": sentence, "audio_chunk": ""
                })
                tts_tasks.append(asyncio.create_task(_tts_or_empty(sentence)))

            # Signal that all text has been sent — frontend stops the streaming cursor
            await websocket.send_json({"type": "text_done"})

            # Send audio chunks as each TTS task finishes (in order)
            for task in tts_tasks:
                encoded_audio = await task
                if encoded_audio:
                    await websocket.send_json({
                        "type": "audio_response", "text": "", "audio_chunk": encoded_audio
                    })

            # Signal that all audio has been sent — frontend enables the play button
            await websocket.send_json({"type": "done"})

            # Persist full AI response
            db.add(ChatHistory(
                user_id=user.id,
                session_id=session_id,
                message_content=" ".join(all_sentences),
                sender="ai"
            ))
            db.commit()

    except WebSocketDisconnect:
        print(f"❌ Student disconnected from session: {session_id}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        try:
            await websocket.send_json({"type": "audio_response", "text": f"System Error: {str(e)}", "audio_chunk": ""})
            await websocket.send_json({"type": "text_done"})
            await websocket.send_json({"type": "done"})
        except Exception:
            pass
