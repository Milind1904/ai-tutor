import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.ai_engine.chains.rag_chain import RAGChain
from app.ai_engine.voice.stt import transcribe_audio_stream
from app.ai_engine.voice.tts import text_to_speech_streaming

router = APIRouter()
rag_engine = RAGChain()

@router.websocket("/{session_id}")
async def websocket_chat(websocket: WebSocket, session_id: str):
    await websocket.accept()
    print(f"🔗 Live connection established for session: {session_id}")
    
    try:
        while True:
            message = await websocket.receive()
            
            if message.get("type") == "websocket.disconnect":
                break
                
            user_text = ""
            if "bytes" in message:
                audio_bytes = message["bytes"]
                user_text = transcribe_audio_stream(audio_bytes)
                print(f"🗣️ Transcribed Text: {user_text}")
            elif "text" in message:
                user_text = message["text"]
                print(f"📝 Received Text: {user_text}")
            
            if user_text:
                current_sentence = ""
                for token in rag_engine.generate_answer_streaming(user_text, session_id):
                    current_sentence += token
                    if any(punct in token for punct in ['.', '!', '?']):
                        clean_sentence = current_sentence.strip()
                        if clean_sentence:
                            print(f"🚀 Streaming sentence: {clean_sentence}")
                            
                            full_audio_bytes = b""
                            try:
                                # Attempt to get audio, but don't crash if it fails
                                async for audio_chunk in text_to_speech_streaming(clean_sentence):
                                    full_audio_bytes += audio_chunk
                            except Exception as tts_err:
                                print(f"⚠️ TTS API blocked/failed: {tts_err}")
                            
                            await websocket.send_json({
                                "text": clean_sentence,
                                "audio": full_audio_bytes.hex()
                            })
                        current_sentence = ""
                        
                clean_sentence = current_sentence.strip()
                if clean_sentence:
                    full_audio_bytes = b""
                    try:
                        async for audio_chunk in text_to_speech_streaming(clean_sentence):
                            full_audio_bytes += audio_chunk
                    except Exception as tts_err:
                        print(f"⚠️ TTS API blocked/failed: {tts_err}")
                        
                    await websocket.send_json({
                        "text": clean_sentence,
                        "audio": full_audio_bytes.hex()
                    })
                    
    except WebSocketDisconnect:
        print(f"❌ Student disconnected from session: {session_id}")
    except Exception as e:
        print(f"⚠️ Error processing AI response: {str(e)}")
        await websocket.send_json({"text": f"System Error: {str(e)}", "audio": ""})
