"""
Endpoint para gestión de mensajes REST (soporte para versiones antiguas de widget).
"""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import List, Optional
from server.core.brain_client import BrainClient

router = APIRouter(prefix="/api/messages", tags=["Mensajes"])
brain = BrainClient()

class MessageRequest(BaseModel):
    content: str
    attachments: Optional[List] = []

@router.get("")
async def get_messages(x_session_token: Optional[str] = Header(None, alias="X-Session-Token")):
    """Obtiene historial de mensajes."""
    if not x_session_token:
        raise HTTPException(status_code=401, detail="Token requerido")
    
    try:
        # TODO: Brain necesita endpoint para obtener historial como cliente
        # Por ahora devolvemos lista vacía o simulada hasta que el Brain lo soporte
        # return await brain.get_history(x_session_token)
        return []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

from server.endpoints.websocket import manager

@router.post("")
async def send_message(
    request: MessageRequest,
    x_session_token: Optional[str] = Header(None, alias="X-Session-Token")
):
    """Envía un mensaje al Brain."""
    if not x_session_token:
        raise HTTPException(status_code=401, detail="Token requerido")
    
    try:
        # Identificar usuario
        user_data = await brain.get_me(x_session_token)
        user_id = user_data["id_cliente"]
        
        # Invocar Brain
        response = await brain.invoke(
            user_id=user_id,
            message=request.content,
            attachments=request.attachments
        )
        
        bot_reply = response.get("response", "...")
        
        # Enviar respuesta por WebSocket para actualizar UI en tiempo real
        await manager.send_message({
            "type": "new_message",
            "content": bot_reply,
            "sender": "bot"
        }, user_id)
        
        return {
            "status": "ok",
            "response": bot_reply,
            "timestamp": "now"
        }
    except Exception as e:
        print(f"Error enviando mensaje: {e}")
        raise HTTPException(status_code=500, detail=str(e))
