from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from server.core.brain_client import BrainClient
from typing import Dict, Any
import json

app = FastAPI(title="ChatGravity V2 Gateway")

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://chat.sci-vacasantana.org", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

brain = BrainClient()
connected_clients: Dict[int, WebSocket] = {}

@app.get("/health")
def health():
    return {"status": "ok", "service": "gateway_v2"}

from server.endpoints import auth, websocket, messages
app.include_router(auth.router)
app.include_router(websocket.router)
app.include_router(messages.router)

# ==============================================================================
# WEBSOCKET (Widget Interface)
# ==============================================================================
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# ... existing code ...

# Servir frontend estático del WIDGET (Cliente)
# Se monta en raíz para que al entrar a justibot.sci... vean el chat cliente
app.mount("/widget", StaticFiles(directory="widget"), name="widget")

@app.get("/")
async def serve_widget():
    return FileResponse("widget/index.html")

# WebSocket Endpoint
@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await websocket.accept()
    print(f"🔌 Client Connected: {client_id}")
    
    # 1. Identify/Register connection
    # For now, we assume client_id is a temp ID or session token.
    # In a real flow, we'd exchange token for user_id via brain.identify
    # For Alpha: we trust the client_id or treat as guest.
    
    # Try to identify with Brain
    try:
        user_data = await brain.identify("WIDGET", {"id": client_id, "is_guest": True})
        internal_user_id = user_data["user_id"]
        connected_clients[internal_user_id] = websocket
    except Exception as e:
        print(f"Auth Failed: {e}")
        await websocket.close(code=4001)
        return

    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            
            # 2. Forward to Brain
            if payload.get("type") == "message":
                response_data = await brain.invoke(
                    user_id=internal_user_id,
                    message=payload.get("content"),
                    attachments=payload.get("attachments", [])
                )
                
                # 3. Reply to Client
                await websocket.send_json({
                    "type": "message",
                    "content": response_data.get("response", "...")
                    # "sender": "bot" implied
                })
                
    except WebSocketDisconnect:
        print(f"🔌 Client Disconnected: {internal_user_id}")
        if internal_user_id in connected_clients:
            del connected_clients[internal_user_id]
