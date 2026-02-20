from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict
import asyncio  

from app.ai_engine.chains.rag_chain import generate_answer

router = APIRouter()

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        self.active_connections[session_id] = websocket
        print(f"🔌 User connected to session: {session_id}")

    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]
            print(f"🛑 User disconnected from session: {session_id}")

    async def send_message(self, message: str, session_id: str):
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_text(message)

manager = ConnectionManager()

@router.websocket("/{session_id}")
async def websocket_chat(websocket: WebSocket, session_id: str):
    await manager.connect(websocket, session_id)
    try:
        while True:
            user_message = await websocket.receive_text()
            print(f"👤 User says: {user_message}", flush=True)
            print("🧠 AI is thinking...", flush=True)
            
            # 🚀 THE FIX: Run the synchronous AI function in a background thread!
            ai_response = await asyncio.to_thread(
                generate_answer, 
                query=user_message, 
                session_id=session_id
            )
            
            print(f"🤖 AI says: {ai_response}", flush=True)
            await manager.send_message(ai_response, session_id)
            
    except WebSocketDisconnect:
        manager.disconnect(session_id)
    except Exception as e:
        print(f"❌ Error during AI generation: {e}", flush=True)
        manager.disconnect(session_id)