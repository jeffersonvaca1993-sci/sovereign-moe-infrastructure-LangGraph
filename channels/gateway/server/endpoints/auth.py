"""
Endpoints de autenticación.
Actúa como proxy hacia el Brain.
"""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import Optional
from server.core.brain_client import BrainClient

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])
brain = BrainClient()

# --- MODELOS ---
class RegistroRequest(BaseModel):
    nombre: str
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

class GoogleLoginRequest(BaseModel):
    id_token: str

@router.post("/guest")
async def login_invitado():
    """Inicio de sesión anónimo (Proxy a Brain)."""
    try:
        return await brain.login_guest()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/config")
async def get_config():
    """Retorna configuración pública para el frontend."""
    return {
        "ws_url": "/api/ws/chat"
    }

@router.post("/google")
async def login_google(
    request: GoogleLoginRequest, 
    authorization: Optional[str] = Header(None)
):
    """Login/Registro con Google (Proxy a Brain)."""
    try:
        return await brain.login_google(request.dict(), authorization)
    except Exception as e:
        # BrainClient ya levanta excepciones limpias si son HTTPStatusError
        # Si es algo más, 500
        print(f"Auth Google Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/register")
async def registro_manual(
    request: RegistroRequest, 
    guest_jwt: Optional[str] = Header(None, alias="guest_jwt") 
):
    """Registro manual (Proxy a Brain)."""
    if not guest_jwt:
        raise HTTPException(status_code=401, detail="Token de invitado requerido")
    
    try:
        return await brain.register(request.dict(), guest_jwt)
    except Exception as e:
        print(f"Registro Error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/login")
async def login_manual(request: LoginRequest):
    """Login manual (Proxy a Brain)."""
    try:
        return await brain.login(request.dict())
    except Exception as e:
        print(f"Login Error: {e}")
        # Si el brain devuelve 401, aquí llegará como excepción
        raise HTTPException(status_code=401, detail=str(e))
@router.post("/admin/login")
async def login_admin(request: LoginRequest):
    """Login admin (Proxy a Brain)."""
    try:
        return await brain.login_admin(request.dict())
    except Exception as e:
        print(f"Login Admin Error: {e}")
        raise HTTPException(status_code=401, detail=str(e))

@router.get("/admin/me")
async def get_admin_me(authorization: str = Header(..., alias="Authorization")):
    """Valida token de admin (Proxy a Brain)."""
    try:
        # Extraer token si viene "Bearer ..."
        token = authorization.split(" ")[1] if " " in authorization else authorization
        return await brain.get_admin_me(token)
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))
