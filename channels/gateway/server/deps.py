from fastapi import Header, HTTPException, Depends
from typing import Optional
from server.core.brain_client import BrainClient

brain = BrainClient()

async def obtener_usuario_actual(
    authorization: Optional[str] = Header(None),
    x_session_token: Optional[str] = Header(None, alias="X-Session-Token")
):
    """
    Recupera el usuario actual validando el token contra el Brain.
    """
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
    elif x_session_token:
        token = x_session_token
        
    if not token:
        raise HTTPException(status_code=401, detail="Token de autenticación faltante")
        
    try:
        # Validar con el Brain
        usuario = await brain.get_me(token)
        return usuario
    except Exception:
        raise HTTPException(status_code=401, detail="Sesión inválida o expirada")
