import json
import re
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from sqlalchemy.orm import Session

from app.ai_engine.chains.rag_chain import RAGChain
from app.ai_engine.chains.interactive_chain import InteractiveChain
from app.ai_engine.voice.stt import transcribe_audio_stream
from app.db import models as db_models
from app.db.models import ChatHistory
from app.api.utils import strip_markdown, tts_or_empty

from app.api.deps import get_current_user, get_db

router = APIRouter()
rag_engine = RAGChain()
interactive_engine = InteractiveChain()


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
        print(f"WebSocket Auth Failed: {e}")
        await websocket.close(code=1008)
        return

    await websocket.accept()

    session_record = db.query(db_models.Session).filter(
        db_models.Session.id == session_id
    ).first()
    if not session_record:
        await websocket.close(code=1008, reason="Session not found")
        return

    is_interactive = session_record.session_type == "interactive"

    # Classic sessions require a processed transcript
    if not is_interactive and not session_record.transcript_text_id:
        await websocket.close(code=1008, reason="Session not ready")
        return

    # Build list of chroma keys (video transcript + attached documents)
    chroma_keys = []
    if session_record.video_s3_key and session_record.transcript_text_id:
        chroma_keys.append(session_record.video_s3_key.split(".")[0])
    docs = db.query(db_models.Document).filter(
        db_models.Document.course_id == session_record.course_id,
        db_models.Document.status == "ready",
    ).all()
    chroma_keys.extend(doc.chroma_key for doc in docs)

    chroma_session_id = chroma_keys[0] if chroma_keys else session_id
    print(f"User {user.id} | DB session {session_id} | ChromaDB key {chroma_session_id}")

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
                        await websocket.send_json({"type": "transcript", "text": user_text})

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

            history_rows = (
                db.query(ChatHistory)
                .filter(
                    ChatHistory.session_id == session_id,
                    ChatHistory.user_id == user.id,
                )
                .order_by(ChatHistory.timestamp.desc())
                .limit(10)
                .all()
            )
            chat_history = [
                {"role": row.sender, "content": row.message_content}
                for row in reversed(history_rows)
            ]

            db.add(ChatHistory(
                user_id=user.id,
                session_id=session_id,
                message_content=user_text,
                sender="user"
            ))

            tts_sentence = ""
            tts_tasks: list[asyncio.Task] = []
            full_text = ""

            if is_interactive:
                def _iter_tokens(q=user_text, keys=chroma_keys, hist=chat_history):
                    return list(interactive_engine.generate_streaming(q, keys, hist))
            else:
                def _iter_tokens(q=user_text, sid=chroma_session_id, hist=chat_history):
                    return list(rag_engine.generate_answer_streaming(q, sid, hist))

            tokens = await asyncio.to_thread(_iter_tokens)

            for token_text in tokens:
                full_text += token_text

                if token_text:
                    await websocket.send_json({
                        "type": "audio_response", "text": token_text, "audio_chunk": ""
                    })

                tts_sentence += token_text
                if any(p in token_text for p in (".", "!", "?")):
                    sentence = tts_sentence.strip()
                    tts_sentence = ""
                    if sentence and not re.search(r"^\s*[|#]", sentence, re.MULTILINE):
                        tts_tasks.append(asyncio.create_task(tts_or_empty(strip_markdown(sentence))))

            if tts_sentence.strip():
                sentence = tts_sentence.strip()
                if not re.search(r"^\s*[|#]", sentence, re.MULTILINE):
                    tts_tasks.append(asyncio.create_task(tts_or_empty(strip_markdown(sentence))))

            await websocket.send_json({"type": "text_done"})

            for task in tts_tasks:
                encoded_audio = await task
                if encoded_audio:
                    await websocket.send_json({
                        "type": "audio_response", "text": "", "audio_chunk": encoded_audio
                    })

            await websocket.send_json({"type": "done"})

            db.add(ChatHistory(
                user_id=user.id,
                session_id=session_id,
                message_content=full_text,
                sender="ai"
            ))
            db.commit()

    except WebSocketDisconnect:
        print(f"Student disconnected from session: {session_id}")
    except Exception as e:
        print(f"Unexpected error: {e}")
        try:
            await websocket.send_json({"type": "audio_response", "text": f"System Error: {str(e)}", "audio_chunk": ""})
            await websocket.send_json({"type": "text_done"})
            await websocket.send_json({"type": "done"})
        except Exception:
            pass
