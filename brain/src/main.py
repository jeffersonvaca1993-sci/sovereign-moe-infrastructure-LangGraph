# src/main.py
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, Any, Optional
import asyncio

from src.database.session import init_db
from src.database.models import ChannelEnum
from src.graph.workflow import create_graph

# Import routers
from src.endpoints.conversations import router as conversations_router
from src.endpoints.admin_ws import router as admin_ws_router
from src.endpoints.auth import router as auth_router

app = FastAPI(title="ChatGravity V2 Brain", version="2.0.0")

# --- CORS ---
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://chat.sci-vacasantana.org",      # Admin Panel
        "https://justibot.sci-vacasantana.org",  # Widget Real
        "http://localhost:5173",                 # Dev Local
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(conversations_router)
app.include_router(admin_ws_router)
app.include_router(auth_router)

# Services (Singletons)
graph_app = None

class InvokeRequest(BaseModel):
    user_id: int
    message_content: str
    attachments: Optional[list] = []


# Background Worker for Queue
async def queue_worker():
    """
    Background task that monitors Redis queues for expired debounces.
    """
    from src.queue.redis_manager import RedisManager
    redis_mgr = RedisManager.get_instance()
    
    print("👀 Redis Queue Worker Started...")
    try:
        while True:
            # 1. Check for ready-to-process batches
            batches = await redis_mgr.check_queues()
            
            for conv_id, aggregated_text in batches:
                print(f"⚙️ Processing Batch for Conv {conv_id}: {aggregated_text[:30]}...")
                try:
                    await process_conversation_batch(conv_id, aggregated_text)
                except Exception as e:
                    print(f"❌ Error processing batch {conv_id}: {e}")
            
            # 2. Sleep briefly to avoid CPU spin
            await asyncio.sleep(1.0)
            
    except asyncio.CancelledError:
        print("🛑 Queue Worker Cancelled")
        await redis_mgr.close()

async def process_conversation_batch(conv_id: int, text: str):
    """
    Process the aggregated text: Invite Graph, Save DB, Notify.
    """
    from datetime import datetime
    from sqlmodel import Session, select
    from src.database.session import engine
    from src.database.models import Conversation, Message, MessageSender, TransaccionesAgente, TipoActor, TipoDesenlace
    from src.endpoints.admin_ws import get_admin_manager
    from src.queue.redis_manager import RedisManager # Importación Lazy

    # 1. Verificar Estado en Redis (Velocidad / Anti-Race Condition)
    redis_mgr = RedisManager.get_instance()
    mode = await redis_mgr.get_conversation_mode(conv_id)
    
    if mode == "manual":
        print(f"🛑 Cable Desconectado (Redis): Conv {conv_id} está en modo manual. Ignorando lote.")
        # Opcional: Notificar que llegó mensaje pero estamos en manual
        await get_admin_manager().notify_new_message(conv_id, "user", text[:50])
        return

    # 2. Respaldo: Verificar DB (Persistencia)
    with Session(engine) as session:
        conversation = session.get(Conversation, conv_id)
        if not conversation:
            print(f"⚠️ Conversación {conv_id} no encontrada durante procesamiento")
            return
            
        # Refresco extra por si acaso, aunque Redis manda
        session.refresh(conversation)
        if conversation.status == "pending_human":
            print(f"🛑 Cable Desconectado (DB): Conv {conv_id} está en 'pending_human'. Ignorando lote.")
            return

        # 3. Lógica de IA (Si llegamos aquí, es automático)
        response_text = f"Hola, recibí tu mensaje: '{text}'. Soy JustiBot (Debounced)."
        
        # 3. Save AI Reply
        agent_message = Message(
            conversation_id=conv_id,
            sender_type=MessageSender.agent,
            content=response_text,
            created_at=datetime.now()
        )
        session.add(agent_message)
        
        # Update conversation
        conversation.updated_at = datetime.now()
        session.add(conversation)
        session.commit()
        session.refresh(agent_message)
        
        # Get AI Employee ID
        from src.database.models import DirectorioEmpleados
        ai_emp = session.exec(select(DirectorioEmpleados).where(DirectorioEmpleados.email == "ai_agent@internal.system")).first()
        ai_id = ai_emp.id_empleado if ai_emp else None

        # 4. Audit
        transaction = TransaccionesAgente(
            id_cliente=conversation.client_id,
            tipo_actor_respuesta=TipoActor.ia,
            tipo_desenlace=TipoDesenlace.respuesta_ia,
            id_empleado_responde=ai_id, # Linked to AI Employee
            input_usuario=text,
            output_respuesta=response_text,
            razonamiento_tecnico="Redis Debounced Batch",
            message_id=agent_message.id
        )
        session.add(transaction)
        session.commit()
        
        # Capture ID for external use
        target_client_id = conversation.client_id
        
    # 5. Notify External (Admin Panel & Widget via Gateway)
    admin_manager = get_admin_manager()
    await admin_manager.notify_new_message(
        conv_id, 
        "agent", 
        response_text[:50],
        author_name="JustiBot",
        author_role="ia"
    )
    
    # Notify Gateway via Webhook (User needs to see it!)
    try:
        import httpx
        import os
        GATEWAY_URL = os.getenv("GATEWAY_URL", "http://gateway:8001") # Internal Docker URL
        
        async with httpx.AsyncClient() as client:
            webhook_url = f"{GATEWAY_URL}/api/webhook"
            print(f"📨 Pushing to Gateway Webhook: {webhook_url} for Client {target_client_id}")
            
            await client.post(webhook_url, json={
                "user_id": target_client_id,
                "content": response_text,
                "sender_type": "agent"
            }, timeout=30.0) # Aumentado a 30s para evitar timeouts en redes lentas
            
    except Exception as e:
        print(f"❌ Error Pushing to Gateway Webhook: {e}")


@app.on_event("startup")
async def on_startup():
    global graph_app
    print("🚀 Initializing V2 Brain...")
    init_db()
    graph_app = create_graph()
    
    # Admin Seed
    try:
        from src.endpoints.auth import setup_admin
        from src.database.session import get_session
        session = next(get_session())
        await setup_admin(session)
    except Exception as e:
        print(f"⚠️ Admin Seed Warning: {e}")
    
    # RAG Seeding (Automático al inicio)
    try:
        from src.rag_engine.transeunte.procesador import indexar_reglamento
        from src.database.models import BaseConocimiento
        from sqlmodel import select, Session
        from src.database.session import engine
        
        # Verificar si ya existe conocimiento para no duplicar en cada reinicio
        with Session(engine) as session:
            existing = session.exec(select(BaseConocimiento).limit(1)).first()
            if not existing:
                print("📚 Ingestando Reglamento Inicial...")
                await indexar_reglamento()
            else:
                print("📚 Base de Conocimiento ya poblada. Saltando ingesta.")
    except Exception as e:
         print(f"⚠️ RAG Ingest Warning: {e}")
         
    # START QUEUE WORKER
    import asyncio
    asyncio.create_task(queue_worker())
        
    print("✅ Brain Online")

@app.get("/health")
def health_check():
    return {"status": "ok", "version": "v2"}


# ==============================================================================
# GRAPH EXECUTION (Fase 1)
# ==============================================================================
@app.post("/api/v2/brain/invoke")
async def invoke_brain(req: InvokeRequest):
    """
    Receives user message, persists it, and queues it for debouncing.
    Returns 202 Accepted immediately.
    """
    from datetime import datetime
    from sqlmodel import Session, select
    from src.database.session import engine
    from src.database.models import Conversation, Message, MessageSender
    from src.endpoints.admin_ws import get_admin_manager
    from src.queue.redis_manager import RedisManager
    import asyncio # For simple file handling (TODO: Expropiador)

    if not graph_app:
        raise HTTPException(status_code=503, detail="Graph not initialized")

    # 1. Get or create conversation for user
    with Session(engine) as session:
        conv_query = select(Conversation).where(
            Conversation.client_id == req.user_id,
            Conversation.status != "closed"
        )
        conversation = session.exec(conv_query).first()
        
        if not conversation:
            conversation = Conversation(
                client_id=req.user_id,
                status="active",
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            session.add(conversation)
            session.commit()
            session.refresh(conversation)
        
        conv_id = conversation.id
        
        # 2. Save user message (Fragmented)
        user_message = Message(
            conversation_id=conv_id,
            sender_type=MessageSender.user,
            content=req.message_content,
            created_at=datetime.now()
        )
        session.add(user_message)
        session.commit()

        # 3. Notify Admin (Real-time Fragment)
        admin_manager = get_admin_manager()
        await admin_manager.notify_new_message(conv_id, "user", req.message_content[:50])

        # 4. Check for Human Takeover
        if conversation.status == "pending_human":
            print(f"🛑 Cable Broken: Conversation {conv_id} is in 'pending_human' mode. Not queuing.")
            return {
                "status": "ignored",
                "reason": "pending_human",
                "conversation_id": conv_id
            }

        # 5. Push to Redis Queue
        redis_mgr = RedisManager.get_instance()
        await redis_mgr.push_message(conv_id, req.message_content)
        
    return {
        "status": "queued",
        "message": "Message buffered for debouncing",
        "conversation_id": conv_id
    }
