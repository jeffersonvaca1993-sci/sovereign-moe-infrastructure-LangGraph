# brain/src/endpoints/conversations.py
"""
Endpoints para gestión de conversaciones y mensajes.
Panel de administración consume estos endpoints.
"""
from fastapi import APIRouter, HTTPException, Query, Header
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from sqlmodel import Session, select

from src.database.session import engine
from src.database.models import Conversation, Message, ClientesActivos, MessageSender

router = APIRouter(prefix="/api/v2", tags=["Conversations"])


# --- Models ---
# --- Models ---
class MessageResponse(BaseModel):
    id: int
    sender_type: str
    content: str
    created_at: datetime
    # New Fields for Identity
    author_name: Optional[str] = None
    author_role: Optional[str] = None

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

class TagRequest(BaseModel):
    tag: str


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
    Obtiene historial y ENRIQUECE con identidad del empleado.
    """
    with Session(engine) as session:
        from src.database.models import DirectorioEmpleados, TransaccionesAgente
        
        # Verificar que existe
        conversation = session.get(Conversation, conv_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversación no encontrada")
        
        # 1. Obtener mensajes raw
        query = select(Message).where(
            Message.conversation_id == conv_id
        ).order_by(Message.created_at.asc()).limit(limit)
        messages = session.exec(query).all()
        
        # 2. Enriquecer Identidad (Bulk)
        # Buscar transacciones vinculadas a estos mensajes
        msg_ids = [m.id for m in messages if m.sender_type == MessageSender.agent]
        
        trans_map = {}
        if msg_ids:
            transactions = session.exec(
                select(TransaccionesAgente).where(TransaccionesAgente.message_id.in_(msg_ids))
            ).all()
            for t in transactions:
                trans_map[t.message_id] = t.id_empleado_responde

        # Buscar info de empleados
        emp_ids = list(set([eid for eid in trans_map.values() if eid is not None]))
        emp_map = {}
        if emp_ids:
            employees = session.exec(
                select(DirectorioEmpleados).where(DirectorioEmpleados.id_empleado.in_(emp_ids))
            ).all()
            for e in employees:
                emp_map[e.id_empleado] = e
        
        # 3. Construir respuesta
        result = []
        for m in messages:
            r_name = None
            r_role = None
            
            if m.sender_type == MessageSender.agent:
                # Intentar resolver empleado
                emp_id = trans_map.get(m.id)
                if emp_id and emp_id in emp_map:
                    emp = emp_map[emp_id]
                    r_name = emp.nombre_real
                    r_role = emp.rol_acceso.value if hasattr(emp.rol_acceso, 'value') else emp.rol_acceso
                else:
                    # Fallback si no hay transaccion (ej: mensajes viejos o error auditoria)
                    # Si no hay match, asumimos que fue la IA (Default system behavior)
                    r_name = "JustiBot" 
                    r_role = "ia" 

            result.append(MessageResponse(
                id=m.id,
                sender_type=m.sender_type.value,
                content=m.content,
                created_at=m.created_at,
                author_name=r_name,
                author_role=r_role
            ))
            
        return result


@router.post("/conversations/{conv_id}/reply")
async def reply_to_conversation(
    conv_id: int, 
    request: ReplyRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Envía una respuesta (Humana) a la conversación.
    """
    import os
    import httpx
    # Lazy imports to avoid circular deps
    from src.database.models import DirectorioEmpleados, TransaccionesAgente, TipoActor, TipoDesenlace
    from src.endpoints.admin_ws import get_admin_manager
    
    print(f"DEBUG: reply_to_conversation Auth Header: {authorization}") 

    with Session(engine) as session:
        # 1. AUTHENTICATION (Validate Admin)
        if not authorization or not authorization.startswith("Bearer admin_sf_"):
            print(f"❌ AUTH FAILED. Header: {authorization}")
            raise HTTPException(status_code=401, detail="Token inválido o ausente")
        token = authorization.split(" ")[1]
        
        admin_user = session.exec(select(DirectorioEmpleados).where(DirectorioEmpleados.current_session_token == token)).first()
        if not admin_user:
            raise HTTPException(status_code=401, detail="Sesión expirada")

        # Capture Admin Info (PRE-COMMIT to avoid DetachedInstanceError)
        admin_id = admin_user.id_empleado
        admin_name = admin_user.nombre_real

        # 2. Verify Conversation
        conversation = session.get(Conversation, conv_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversación no encontrada")
        
        # 3. Create Message (Standard Agent)
        sender = MessageSender.agent
        # Metadato extra para saber que fue humano (opcional)
        
        new_message = Message(
            conversation_id=conv_id,
            sender_type=sender,
            content=request.content,
            created_at=datetime.now()
        )
        session.add(new_message)
        
        # Update Status
        conversation.updated_at = datetime.now()
        if conversation.status == "pending_human":
            conversation.status = "active" # Or keep pending? Usually replying makes it active or handled.
        
        session.add(conversation)
        session.commit()
        session.refresh(new_message)
        
        # 4. AUDIT (Transacción Humana)
        transaction = TransaccionesAgente(
            id_cliente=conversation.client_id,
            tipo_actor_respuesta=TipoActor.empleado,
            tipo_desenlace=TipoDesenlace.intervencion_humana,
            id_empleado_responde=admin_id, # LINKED TO ADMIN (Via ID)
            input_usuario="[Respuesta Manual]",
            output_respuesta=request.content,
            razonamiento_tecnico="Manual Reply via Admin Panel",
            message_id=new_message.id
        )
        session.add(transaction)
        session.commit()

        # Capture IDs for delivery
        target_client_id = conversation.client_id
        msg_content = new_message.content
        msg_id = new_message.id
        
    # 5. DELIVERY (Fixing the TODOs)
    
    # A. Notify Admin Panel (Sync UI)
    await get_admin_manager().notify_new_message(
        conv_id, 
        "agent", 
        msg_content[:50],
        author_name=admin_name,
        author_role="admin"
    )
    
    # B. Gateway Webhook (Deliver to User)
    try:
        GATEWAY_URL = os.getenv("GATEWAY_URL", "http://gateway:8001")
        async with httpx.AsyncClient() as client:
            webhook_url = f"{GATEWAY_URL}/api/webhook"
            print(f"📨 Manual Reply Pushing to Gateway: {webhook_url} for Client {target_client_id}")
            
            # Send as 'agent' (Standard)
            await client.post(webhook_url, json={
                "user_id": target_client_id,
                "content": msg_content,
                "sender_type": "agent" 
            }, timeout=10.0)
            
    except Exception as e:
        print(f"❌ Error Pushing Manual Reply to Gateway: {e}")
        
    return {
        "status": "ok",
        "message_id": msg_id,
        "content": msg_content
    }


@router.post("/conversations/{conv_id}/tags")
async def add_tag(conv_id: int, request: TagRequest):
    """
    Agrega una etiqueta y verifica si debe activar un Agente.
    """
    with Session(engine) as session:
        conversation = session.get(Conversation, conv_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversación no encontrada")
        
        # Lógica de Tags (Evitar duplicados)
        # SQLAlchemy JSONB to list
        current_tags = list(conversation.tags) if conversation.tags else []
        
        if request.tag not in current_tags:
            current_tags.append(request.tag)
            conversation.tags = current_tags
            conversation.updated_at = datetime.now()
            session.add(conversation)
            session.commit()
            
            # --- ZONA DE DISPARADORES DE AGENTES ---
            if request.tag.upper() == "AUDITORIA":
                print(f"🤖 ACTIVANDO AGENTE AUDITOR para Conv {conv_id}...")
                # Aquí se llamaría a graph_app.invoke(...) más adelante
            
            # Notificar al WS Admin
            from src.endpoints.admin_ws import get_admin_manager
            await get_admin_manager().notify_status_change(conv_id, "updated") # Generic update
            # Broadcast specific tag event
            await get_admin_manager().broadcast({
                "event": "tags_updated",
                "conversation_id": conv_id,
                "tags": current_tags
            })

        return {"status": "ok", "tags": conversation.tags}




    return {"status": "ok", "tags": current_tags}


class AssignModeRequest(BaseModel):
    mode: str = "auto" # auto | manual

@router.post("/conversations/{conv_id}/assign_mode")
async def assign_conversation_mode(conv_id: int, request: AssignModeRequest):
    """
    Controla quién responde: IA (auto) o Humano (manual).
    Actualiza DB y Redis para cambios inmediatos.
    """
    from src.queue.redis_manager import RedisManager # Lazy import
    
    with Session(engine) as session:
        conversation = session.get(Conversation, conv_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversación no encontrada")
        
        previous_status = conversation.status
        new_status = "active" if request.mode == "auto" else "pending_human"
        
        # 1. Actualizar DB (Persistencia)
        conversation.status = new_status
        conversation.updated_at = datetime.now()
        session.add(conversation)
        session.commit()
        
        # 2. Actualizar Redis (Velocidad / Lock)
        redis_mgr = RedisManager.get_instance()
        await redis_mgr.set_conversation_mode(conv_id, request.mode)
        
        # Notificar si hubo cambio
        if previous_status != new_status:
            from src.endpoints.admin_ws import get_admin_manager
            await get_admin_manager().notify_status_change(conv_id, new_status)
        
        return {
            "status": "ok", 
            "mode": request.mode,
            "conversation_status": new_status,
            "redis_synced": True
        }
