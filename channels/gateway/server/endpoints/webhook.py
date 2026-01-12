from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from server.endpoints.websocket import manager

router = APIRouter(prefix="/api/webhook", tags=["Webhook"])

class BrainMessage(BaseModel):
    user_id: int
    content: str
    sender_type: str = "agent"

@router.post("")
async def receive_brain_message(msg: BrainMessage):
    """
    Recibe mensajes asíncronos desde el Brain (via Redis worker).
    """
    print(f"🪝 Webhook received for User {msg.user_id}: {msg.content[:30]}...")
    
    # Push to WebSocket
    await manager.send_message({
        "type": "new_message",
        "content": msg.content,
        "sender": "bot" if msg.sender_type == "agent" else msg.sender_type
    }, msg.user_id)
    
    return {"status": "delivered"}
