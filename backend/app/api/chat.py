from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import json

from app.ai_engine.chains.rag_chain import generate_answer
from app.ai_engine.voice.stt import transcribe_audio_stream

router = APIRouter()

@router.websocket("/{session_id}")
async def websocket_chat(websocket: WebSocket, session_id: str):
    """
    The Real-Time AI Orchestrator that handles text, voice, and RAG generation.
    """
    await websocket.accept()
    print(f"🔗 Live connection established for session: {session_id}")
    
    try:
        while True:
            message = await websocket.receive()
            
            # --- THE FIX: Safely exit if the browser closes the connection ---
            if message.get("type") == "websocket.disconnect":
                print(f"❌ Student disconnected from session: {session_id}")
                break
                
            user_text = ""
            
            # 1. Voice Data Handling (Speech-to-Text)
            if "bytes" in message:
                audio_bytes = message["bytes"]
                print(f"🎤 Received Voice Audio: {len(audio_bytes)} bytes")
                await websocket.send_text("Listening...")
                
                user_text = transcribe_audio_stream(audio_bytes)
                print(f"🗣️ Transcribed Text: {user_text}")
            
            # 2. Text Data Handling
            elif "text" in message:
                user_text = message["text"]
                print(f"📝 Received Text: {user_text}")
            
            # 3. Call the AI Engine if we have text to process
            if user_text:
                response = generate_answer(user_text, session_id)
                final_answer = response.get("answer", str(response)) if isinstance(response, dict) else str(response)
                await websocket.send_text(final_answer)
                
    except WebSocketDisconnect:
        print(f"❌ Student disconnected from session: {session_id}")
    except Exception as e:
        print(f"⚠️ Error processing AI response: {str(e)}")
