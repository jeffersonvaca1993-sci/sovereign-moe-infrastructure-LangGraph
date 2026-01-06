# src/main.py
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, Any, Optional

from src.database.session import init_db
from src.database.models import ChannelEnum
from src.graph.workflow import create_graph

# Import routers
from src.endpoints.conversations import router as conversations_router
from src.endpoints.admin_ws import router as admin_ws_router
from src.endpoints.auth import router as auth_router

app = FastAPI(title="ChatGravity V2 Brain", version="2.0.0")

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
    Triggers the LangGraph workflow.
    Persists messages in DB and notifies admin panel.
    """
    from datetime import datetime
    from sqlmodel import Session, select
    from src.database.session import engine
    from src.database.models import Conversation, Message, MessageSender
    from src.endpoints.admin_ws import get_admin_manager
    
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
        
        # 2. Save user message
        user_message = Message(
            conversation_id=conv_id,
            sender_type=MessageSender.user,
            content=req.message_content,
            created_at=datetime.now()
        )
        session.add(user_message)
        session.commit()

    # 3. Build Initial State and run graph
    initial_state = {
        "meta": {"user_id": req.user_id, "conversation_id": conv_id},
        "instruction": {
            "config_business": {
                "experts": ["EXPERTO_PRUEBA"]
            }
        },
        "chat_history": [],
        "context": {},
        "user_input": {"content": req.message_content, "attachments": req.attachments},
        "analysis": [],
        "next_step": None,
        "final_response": None
    }
    
    print(f"🧠 Invoking Graph for User {req.user_id}, Conv {conv_id}")
    
    final_output = graph_app.invoke(initial_state)
    response_text = final_output.get("final_response", "...")

    # 4. Save agent response
    with Session(engine) as session:
        agent_message = Message(
            conversation_id=conv_id,
            sender_type=MessageSender.agent,
            content=response_text,
            created_at=datetime.now()
        )
        session.add(agent_message)
        
        # Update conversation timestamp
        conversation = session.get(Conversation, conv_id)
        if conversation:
            conversation.updated_at = datetime.now()
        
        session.commit()

    # 5. Notify admin panel
    admin_manager = get_admin_manager()
    await admin_manager.notify_new_message(conv_id, "user", req.message_content[:50])
    await admin_manager.notify_new_message(conv_id, "agent", response_text[:50])

    return {
        "response": response_text,
        "conversation_id": conv_id,
        "debug_trace": [a["expert"] for a in final_output.get("analysis", [])]
    }
