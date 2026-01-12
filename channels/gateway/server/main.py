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

from server.endpoints import webhook
app.include_router(webhook.router)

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

# Duplicate/Legacy WebSocket endpoint removed.
# Refer to server/endpoints/websocket.py for the active handler.
