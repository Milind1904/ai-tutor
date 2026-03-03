import json
import base64
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai_engine.chains.rag_chain import RAGChain
from app.ai_engine.voice.stt import transcribe_audio_stream
from app.ai_engine.voice.tts import text_to_speech_streaming

from app.api.deps import get_current_user, get_db

router = APIRouter()
rag_engine = RAGChain()

@router.websocket("/{session_id}")
async def websocket_chat(
    websocket: WebSocket, 
    session_id: str,
    token: str = Query(...), # Require the token in the URL: ws://...?token=xyz
    db: Session = Depends(get_db)
):
    # 1. Manually verify the token before accepting the connection
    try:
        user = get_current_user(token=token, db=db)
    except Exception as e:
        print(f"⚠️ WebSocket Auth Failed: {e}")
        await websocket.close(code=1008) 
        return

    # 2. If token is valid, accept the connection
    await websocket.accept()
    print(f"🔗 Secure connection established for user {user.id} on session: {session_id}")
    
    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
                
            user_text = ""
            if "bytes" in message:
                audio_bytes = message["bytes"]
                raw_text = transcribe_audio_stream(audio_bytes)
                
                # Sanitize Whisper's empty/silent outputs
                if raw_text:
                    clean_raw = raw_text.strip()
                    # Catch common silence hallucinations
                    if clean_raw not in ["", ".", "...", " ."]: 
                        user_text = clean_raw
                        
            elif "text" in message:
                user_text = message["text"].strip()
            
            if user_text:
                current_sentence = ""
                for token_text in rag_engine.generate_answer_streaming(user_text, session_id):
                    current_sentence += token_text
                    if any(punct in token_text for punct in ['.', '!', '?']):
                        clean_sentence = current_sentence.strip()
                        if clean_sentence:
                            full_audio_bytes = b""
                            try:
                                async for audio_chunk in text_to_speech_streaming(clean_sentence):
                                    full_audio_bytes += audio_chunk
                            except Exception as tts_err:
                                print(f"⚠️ TTS Error: {tts_err}")
                            
                            # Encode audio as Base64 for the frontend
                            encoded_audio = base64.b64encode(full_audio_bytes).decode('utf-8') if full_audio_bytes else ""
                            
                            await websocket.send_json({
                                "text": clean_sentence,
                                "audio": encoded_audio
                            })
                        current_sentence = ""
                        
                clean_sentence = current_sentence.strip()
                if clean_sentence:
                    full_audio_bytes = b""
                    try:
                        async for audio_chunk in text_to_speech_streaming(clean_sentence):
                            full_audio_bytes += audio_chunk
                    except Exception as tts_err:
                        print(f"⚠️ TTS Error: {tts_err}")
                        
                    # Encode audio as Base64 for the frontend
                    encoded_audio = base64.b64encode(full_audio_bytes).decode('utf-8') if full_audio_bytes else ""
                        
                    await websocket.send_json({
                        "text": clean_sentence,
                        "audio": encoded_audio
                    })
            else:
                # NEW: Prevent the frontend (and test script) from freezing!
                await websocket.send_json({
                    "text": "I didn't quite catch that. Could you repeat?",
                    "audio": "" # No audio sent to save TTS generation time
                })
                    
    except WebSocketDisconnect:
        print(f"❌ Student disconnected from session: {session_id}")
    except Exception as e:
        await websocket.send_json({"text": f"System Error: {str(e)}", "audio": ""})