# brain/src/endpoints/conversations.py
"""
Endpoints para gestión de conversaciones y mensajes.
Panel de administración consume estos endpoints.
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from sqlmodel import Session, select

from src.database.session import engine
from src.database.models import Conversation, Message, ClientesActivos, MessageSender

router = APIRouter(prefix="/api/v2", tags=["Conversations"])


# --- Models ---
class MessageResponse(BaseModel):
    id: int
    sender_type: str
    content: str
    created_at: datetime

class ConversationResponse(BaseModel):
    id: int
    client_id: int
    client_name: str
    status: str
    last_message: Optional[str]
    updated_at: datetime

class ReplyRequest(BaseModel):
    content: str
    sender_type: str = "agent"  # agent | system


# --- Endpoints ---

@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    status: Optional[str] = Query(None, description="Filtrar por estado: active, pending_human, closed")
):
    """
    Lista todas las conversaciones.
    Panel Admin usa esto para mostrar inbox.
    """
    with Session(engine) as session:
        query = select(Conversation).order_by(Conversation.updated_at.desc())
        
        if status:
            query = query.where(Conversation.status == status)
        
        conversations = session.exec(query).all()
        
        result = []
        for conv in conversations:
            # Obtener cliente
            client = session.get(ClientesActivos, conv.client_id)
            client_name = client.nombre_alias if client else "Desconocido"
            
            # Obtener último mensaje
            last_msg_query = select(Message).where(
                Message.conversation_id == conv.id
            ).order_by(Message.created_at.desc()).limit(1)
            last_msg = session.exec(last_msg_query).first()
            
            result.append(ConversationResponse(
                id=conv.id,
                client_id=conv.client_id,
                client_name=client_name,
                status=conv.status,
                last_message=last_msg.content[:50] if last_msg else None,
                updated_at=conv.updated_at
            ))
        
        return result


@router.get("/conversations/{conv_id}/messages", response_model=List[MessageResponse])
async def get_messages(
    conv_id: int,
    limit: int = Query(50, le=200, description="Cantidad de mensajes")
):
    """
    Obtiene historial de mensajes de una conversación.
    """
    with Session(engine) as session:
        # Verificar que existe
        conversation = session.get(Conversation, conv_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversación no encontrada")
        
        # Obtener mensajes
        query = select(Message).where(
            Message.conversation_id == conv_id
        ).order_by(Message.created_at.asc()).limit(limit)
        
        messages = session.exec(query).all()
        
        return [
            MessageResponse(
                id=msg.id,
                sender_type=msg.sender_type.value,
                content=msg.content,
                created_at=msg.created_at
            )
            for msg in messages
        ]


@router.post("/conversations/{conv_id}/reply")
async def reply_to_conversation(conv_id: int, request: ReplyRequest):
    """
    Envía una respuesta a la conversación.
    Usado por el Panel Admin cuando un agente responde.
    """
    with Session(engine) as session:
        # Verificar conversación
        conversation = session.get(Conversation, conv_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversación no encontrada")
        
        # Crear mensaje
        sender = MessageSender.agent if request.sender_type == "agent" else MessageSender.system
        
        new_message = Message(
            conversation_id=conv_id,
            sender_type=sender,
            content=request.content,
            created_at=datetime.now()
        )
        session.add(new_message)
        
        # Actualizar conversación
        conversation.updated_at = datetime.now()
        if conversation.status == "pending_human":
            conversation.status = "active"
        
        session.commit()
        session.refresh(new_message)
        
        # TODO: Notificar al Gateway para enviar al Widget vía WebSocket
        # TODO: Notificar admin_ws para actualizar panel
        
        return {
            "status": "ok",
            "message_id": new_message.id,
            "content": new_message.content
        }
