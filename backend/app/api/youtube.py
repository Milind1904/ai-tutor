import json
import re
import asyncio
import uuid as uuid_lib
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session as DBSession

from app.ai_engine.chains.rag_chain import RAGChain
from app.ai_engine.chains.quiz_chain import QuizChain
from app.ai_engine.voice.stt import transcribe_audio_stream
from app.db.models import YouTubeSession, ChatHistory
from app.api.deps import get_current_user, get_db
from app.api.utils import strip_markdown, tts_or_empty
from app.services.youtube_tasks import process_youtube_for_ai

router = APIRouter()
rag_engine = RAGChain()
quiz_gen = QuizChain()

_YT_VIDEO_ID_RE = re.compile(r'(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})')


class YouTubeCreateRequest(BaseModel):
    url: str


class YouTubeSessionResponse(BaseModel):
    id: str
    youtube_url: str
    video_id: str
    title: Optional[str]
    status: str
    transcript_text_id: Optional[str]
    created_at: Optional[str]

    class Config:
        from_attributes = True


def _extract_video_id(url: str) -> Optional[str]:
    m = _YT_VIDEO_ID_RE.search(url)
    return m.group(1) if m else None


async def _fetch_title(video_id: str) -> Optional[str]:
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://www.youtube.com/oembed",
                params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
            )
            if resp.status_code == 200:
                return resp.json().get("title")
    except Exception:
        pass
    return None


def _session_to_response(s: YouTubeSession) -> YouTubeSessionResponse:
    return YouTubeSessionResponse(
        id=str(s.id),
        youtube_url=s.youtube_url,
        video_id=s.video_id,
        title=s.title,
        status=s.status,
        transcript_text_id=s.transcript_text_id,
        created_at=s.created_at.isoformat() if s.created_at else None,
    )


# ── REST endpoints ────────────────────────────────────────────────────────────

@router.post("/sessions", response_model=YouTubeSessionResponse)
async def create_youtube_session(
    payload: YouTubeCreateRequest,
    background_tasks: BackgroundTasks,
    db: DBSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    video_id = _extract_video_id(payload.url)
    if not video_id:
        raise HTTPException(status_code=422, detail="Invalid YouTube URL")

    title = await _fetch_title(video_id)

    new_session = YouTubeSession(
        user_id=current_user.id,
        youtube_url=payload.url,
        video_id=video_id,
        title=title,
        status="processing",
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    background_tasks.add_task(process_youtube_for_ai, str(new_session.id), video_id)

    return _session_to_response(new_session)


@router.get("/sessions", response_model=List[YouTubeSessionResponse])
async def list_youtube_sessions(
    db: DBSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    rows = (
        db.query(YouTubeSession)
        .filter(YouTubeSession.user_id == current_user.id)
        .order_by(YouTubeSession.created_at.desc())
        .all()
    )
    return [_session_to_response(r) for r in rows]


@router.get("/sessions/{session_id}", response_model=YouTubeSessionResponse)
async def get_youtube_session(
    session_id: str,
    db: DBSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    row = db.query(YouTubeSession).filter(
        YouTubeSession.id == session_id,
        YouTubeSession.user_id == current_user.id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")
    return _session_to_response(row)


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_youtube_session(
    session_id: str,
    db: DBSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    row = db.query(YouTubeSession).filter(
        YouTubeSession.id == session_id,
        YouTubeSession.user_id == current_user.id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")

    # Delete ChromaDB embeddings if they exist
    if row.transcript_text_id:
        try:
            import chromadb
            client = chromadb.PersistentClient(path="./chroma_data")
            collection = client.get_collection("lecture_transcripts")
            results = collection.get(where={"session_id": row.transcript_text_id})
            if results["ids"]:
                collection.delete(ids=results["ids"])
        except Exception as e:
            print(f"Could not delete ChromaDB embeddings: {e}")

    db.query(ChatHistory).filter(ChatHistory.youtube_session_id == session_id).delete(synchronize_session=False)
    db.delete(row)
    db.commit()


@router.get("/history/{youtube_session_id}")
async def get_youtube_chat_history(
    youtube_session_id: str,
    db: DBSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    rows = (
        db.query(ChatHistory)
        .filter(
            ChatHistory.youtube_session_id == youtube_session_id,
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


# ── Quiz endpoints ───────────────────────────────────────────────────────────

class YouTubeQuizAnswerSchema(BaseModel):
    question: str
    user_answer: int
    correct_answer: int

class YouTubeQuizSubmitSchema(BaseModel):
    session_id: str
    answers: List[YouTubeQuizAnswerSchema]


@router.get("/quiz/{youtube_session_id}")
async def generate_youtube_quiz(
    youtube_session_id: str,
    num_questions: int = Query(default=10, ge=1, le=20),
    db: DBSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    row = db.query(YouTubeSession).filter(
        YouTubeSession.id == youtube_session_id,
        YouTubeSession.user_id == current_user.id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")
    if row.status != "ready" or not row.transcript_text_id:
        raise HTTPException(status_code=423, detail="Session is still processing. Try again once it is ready.")
    try:
        quiz_data = quiz_gen.generate_quiz(session_id=row.transcript_text_id, num_questions=num_questions)
        return quiz_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {str(e)}")


@router.post("/quiz/submit")
async def submit_youtube_quiz(
    payload: YouTubeQuizSubmitSchema,
    current_user=Depends(get_current_user),
):
    total = len(payload.answers)
    score = sum(1 for a in payload.answers if a.user_answer == a.correct_answer)
    percentage = (score / total * 100) if total > 0 else 0
    return {
        "message": "Quiz graded!",
        "user_id": str(current_user.id),
        "score": score,
        "total": total,
        "percentage": percentage,
    }


# ── WebSocket ─────────────────────────────────────────────────────────────────

@router.websocket("/ws/{youtube_session_id}")
async def websocket_youtube_chat(
    websocket: WebSocket,
    youtube_session_id: str,
    token: str = Query(...),
    db: DBSession = Depends(get_db),
):
    try:
        user = get_current_user(token=token, db=db)
    except Exception as e:
        print(f"YouTube WS Auth Failed: {e}")
        await websocket.close(code=1008)
        return

    await websocket.accept()

    yt_session = db.query(YouTubeSession).filter(
        YouTubeSession.id == youtube_session_id,
        YouTubeSession.user_id == user.id,
    ).first()

    if not yt_session or yt_session.status != "ready" or not yt_session.transcript_text_id:
        await websocket.close(code=1008, reason="Session not ready")
        return

    chroma_key = yt_session.transcript_text_id
    print(f"YouTube WS | User {user.id} | Session {youtube_session_id} | ChromaDB key {chroma_key}")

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
                    ChatHistory.youtube_session_id == youtube_session_id,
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
                youtube_session_id=youtube_session_id,
                message_content=user_text,
                sender="user"
            ))

            tts_sentence = ""
            tts_tasks: list[asyncio.Task] = []
            full_text = ""

            def _iter_tokens(q=user_text, sid=chroma_key, hist=chat_history):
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
                youtube_session_id=youtube_session_id,
                message_content=full_text,
                sender="ai"
            ))
            db.commit()

    except WebSocketDisconnect:
        print(f"Disconnected from YouTube session: {youtube_session_id}")
    except Exception as e:
        print(f"Unexpected error in YouTube WS: {e}")
        try:
            await websocket.send_json({"type": "audio_response", "text": f"System Error: {str(e)}", "audio_chunk": ""})
            await websocket.send_json({"type": "text_done"})
            await websocket.send_json({"type": "done"})
        except Exception:
            pass
