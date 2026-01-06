"""
WebSocket endpoint para comunicación en tiempo real.
Sin dependencias de Chatwoot.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from typing import Dict
from server.core.brain_client import BrainClient

router = APIRouter(prefix="/api/ws", tags=["WebSocket"])
brain = BrainClient()

class ConnectionManager:
    """Gestiona conexiones WebSocket activas."""
    
    def __init__(self):
        self.active_connections: Dict[int, WebSocket] = {}

    async def connect(self, user_id: int, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket
        print(f"🔌 Usuario {user_id} conectado.")

    def disconnect(self, user_id: int):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
            print(f"🔌 Usuario {user_id} desconectado.")

    async def send_message(self, message: dict, user_id: int):
        websocket = self.active_connections.get(user_id)
        if websocket:
            try:
                await websocket.send_json(message)
            except Exception as e:
                print(f"Error enviando a {user_id}: {e}")
                self.disconnect(user_id)


manager = ConnectionManager()


@router.websocket("/chat")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(None)):
    """
    Mantiene conexión WebSocket con el cliente.
    """
    if not token:
        await websocket.close(code=4003)
        return

    try:
        user_data = await brain.get_me(token)
    except Exception:
        await websocket.close(code=4003)
        return

    user_id = user_data["id_cliente"]
    await manager.connect(user_id, websocket)
    
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
            # TODO: Handle incoming messages to Brain?
            # Currently just pings.
    except WebSocketDisconnect:
        manager.disconnect(user_id)
