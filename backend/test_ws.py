import asyncio
import websockets
import json
import base64
import wave
import struct

# --- ⚠️ CONFIGURATION: CHANGE THESE BEFORE RUNNING ⚠️ ---
# You must get a real session_id from your DB and a fresh token from /auth/login
SESSION_ID = "970d3fa0-8cbe-40d6-8fe0-80f01521c54e"
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbkBleGFtcGxlLmNvbSIsInJvbGUiOiJhZG1pbiIsImV4cCI6MTc3MjUyNTY4MH0.Jlj6GrCFK2UYi7OFbYlO-ow7et1KKg0grdGXsF6l1bk"
WS_URL = f"ws://127.0.0.1:8000/chat/{SESSION_ID}?token={TOKEN}"
AUDIO_FILE = "dummy_test.wav"

def create_dummy_audio():
    """Generates a 1-second silent WAV file to simulate microphone input."""
    with wave.open(AUDIO_FILE, 'wb') as wav:
        wav.setnchannels(1) # Mono
        wav.setsampwidth(2) # 16-bit
        wav.setframerate(16000) # 16kHz
        # Write 1 second of silence (zeroed bytes)
        for _ in range(16000):
            wav.writeframesraw(struct.pack('<h', 0))
    print(f"✅ Created dummy audio file: {AUDIO_FILE}")

async def run_test():
    create_dummy_audio()
    print(f"🔌 Attempting to connect to {WS_URL}...")
    
    try:
        # Connect to your FastAPI WebSocket
        async with websockets.connect(WS_URL) as ws:
            print("🟢 Connected successfully!")

            # --- TEST 1: Text Input ---
            print("\n💬 Sending Text: 'Hello AI!'")
            await ws.send("Hello AI!") # FastAPI sees this as message["text"]
            
            response = await ws.recv()
            data = json.loads(response)
            print(f"🤖 AI Text Response: {data.get('text')}")
            
            # --- TEST 2: Audio Blob Input ---
            print(f"\n🎤 Sending Binary Audio ({AUDIO_FILE})...")
            with open(AUDIO_FILE, "rb") as f:
                audio_bytes = f.read()
            
            await ws.send(audio_bytes) # FastAPI sees this as message["bytes"]
            
            response = await ws.recv()
            data = json.loads(response)
            print(f"🤖 AI Text Response (from STT): {data.get('text')}")
            
            if data.get("audio"):
                print("🎵 SUCCESS! Received Base64 encoded audio back from the AI.")
                
    except websockets.exceptions.InvalidStatusCode as e:
        print(f"❌ Connection rejected (Code {e.status_code}). Check your Token and Session ID!")
    except Exception as e:
        print(f"❌ Test Failed: {e}")

if __name__ == "__main__":
    asyncio.run(run_test())