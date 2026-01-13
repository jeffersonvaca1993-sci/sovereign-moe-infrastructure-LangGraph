# brain/src/endpoints/admin_ws.py
"""
WebSocket para Panel de Administración.
Notifica eventos en tiempo real: nuevos mensajes, cambios de estado.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from typing import Dict, Set
import json

router = APIRouter(tags=["Admin WebSocket"])


class AdminConnectionManager:
    """Gestiona conexiones WebSocket de administradores."""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
    
    async def connect(self, employee_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[employee_id] = websocket
        print(f"🔌 Admin conectado: {employee_id}")
    
    def disconnect(self, employee_id: str):
        if employee_id in self.active_connections:
            del self.active_connections[employee_id]
            print(f"🔌 Admin desconectado: {employee_id}")
    
    async def broadcast(self, event: dict):
        """Envía evento a todos los admins conectados."""
        message = json.dumps(event)
        disconnected = []
        
        for emp_id, ws in self.active_connections.items():
            try:
                await ws.send_text(message)
            except Exception:
                disconnected.append(emp_id)
        
        # Limpiar conexiones muertas
        for emp_id in disconnected:
            self.disconnect(emp_id)
    
    async def notify_new_message(self, conversation_id: int, sender_type: str, preview: str, author_name: str = None, author_role: str = None):
        """Notifica que hay un nuevo mensaje."""
        await self.broadcast({
            "event": "new_message",
            "conversation_id": conversation_id,
            "sender_type": sender_type,
            "preview": preview[:50],
            "author_name": author_name,
            "author_role": author_role
        })
    
    async def notify_new_conversation(self, conversation_id: int, client_name: str):
        """Notifica que hay una nueva conversación."""
        await self.broadcast({
            "event": "new_conversation",
            "conversation_id": conversation_id,
            "client_name": client_name
        })
    
    async def notify_status_change(self, conversation_id: int, new_status: str):
        """Notifica cambio de estado de conversación."""
        await self.broadcast({
            "event": "status_change",
            "conversation_id": conversation_id,
            "status": new_status
        })


# Singleton para acceso global
admin_manager = AdminConnectionManager()


@router.websocket("/ws/admin")
async def admin_websocket(
    websocket: WebSocket,
    token: str = Query(None, description="Token de empleado")
):
    """
    WebSocket para administradores/agentes.
    Reciben notificaciones en tiempo real de nuevos mensajes.
    """
    # TODO: Validar token de empleado contra DirectorioEmpleados
    # Por ahora aceptamos cualquier conexión con token
    if not token:
        await websocket.close(code=4003)
        return
    
    employee_id = token  # Simplificado, debería ser el ID real del empleado
    
    await admin_manager.connect(employee_id, websocket)
    
    try:
        while True:
            # Mantener conexión viva, escuchar pings
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        admin_manager.disconnect(employee_id)
    except Exception as e:
        print(f"Error WebSocket Admin: {e}")
        admin_manager.disconnect(employee_id)


# Función helper para notificar desde otros módulos
def get_admin_manager() -> AdminConnectionManager:
    return admin_manager
