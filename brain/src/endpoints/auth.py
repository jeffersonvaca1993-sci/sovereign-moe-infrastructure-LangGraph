"""
Endpoints de autenticación centralizados en el Brain.
Reemplaza la lógica fragmentada del Gateway.
"""
from fastapi import APIRouter, HTTPException, Header, Depends, Request
from pydantic import BaseModel
from typing import Optional, Dict, Any
import secrets
from datetime import datetime
from sqlmodel import Session, select
import os

from src.database.session import get_session
from src.database.models import ClientesActivos, ChannelEnum, EstadoCicloCliente
from src.auth.manager import auth_backend, fastapi_users, UserRead, UserCreate

from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from passlib.context import CryptContext

# Configuración de Passlib (Legacy/Admin)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

# Router principal
router = APIRouter(prefix="/api/v2/auth", tags=["Autenticación"])

# 1. FastAPI Users Standard Routers
# /jwt/login
router.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/jwt",
)

# /register
router.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/jwt", 
)

# /users (me, update)
router.include_router(
    fastapi_users.get_users_router(UserRead, UserCreate),
    prefix="/users",
)

# --- MODELOS CUSTOM ---
class IdentifyRequest(BaseModel):
    channel: str # widget, whatsapp, etc
    payload: Dict[str, Any]

class GoogleLoginRequest(BaseModel):
    id_token: str

class LoginRequest(BaseModel):
    email: str
    password: str

# --- ENDPOINTS CUSTOM (Legacy/Guest) ---

@router.post("/identify")
async def identify_user(req: IdentifyRequest, session: Session = Depends(get_session)):
    """
    Identifica o crea un usuario basado en el canal.
    Usado por canales como Whatsapp/Widget para resolver identidad.
    """
    try:
        channel_enum = ChannelEnum(req.channel)
    except ValueError:
        channel_enum = ChannelEnum.widget

    user_id = str(req.payload.get("channel_user_id") or req.payload.get("id"))
    
    statement = select(ClientesActivos).where(
        ClientesActivos.channel_user_id == user_id,
        ClientesActivos.channel_type == channel_enum
    )
    user = session.exec(statement).first()

    if not user:
        # Crear nuevo
        is_guest = req.payload.get("is_guest", True)
        user = ClientesActivos(
            channel_type=channel_enum,
            channel_user_id=user_id,
            nombre_alias=req.payload.get("name", "Invitado"),
            email=req.payload.get("email"), # Puede ser None
            hashed_password=None, # Sin password
            is_active=True,
            estado_ciclo=EstadoCicloCliente.invitado if is_guest else EstadoCicloCliente.prospecto,
            credencial_externa=f"guest_{user_id}" if is_guest else None
        )
        session.add(user)
        session.commit()
        session.refresh(user)

    return {
        "user_id": user.id, # Int PK (mapped internally to ID in FastAPI users)
        "alias": user.nombre_alias,
        "status": user.estado_ciclo,
        "token": None # FastAPI Users doesn't give unlimited session tokens like this anymore.
    }

@router.post("/guest")
async def create_guest(session: Session = Depends(get_session)):
    """Crea un usuario invitado anónimo."""
    uuid_invitado = secrets.token_hex(8)
    credencial = f"guest_{uuid_invitado}"
    
    # Creamos un usuario "incompleto" que FastAPI Users puede manejar si permitimos nulos
    # En ClientesActivos, email y hashed_password son opcionales en el modelo init pero FastAPI users require valid rows?
    # SQLAlchemyBaseUserTable generally expects keys.
    # Para guest, usaremos un email fake interno? 
    # O mejor: manejamos guest fuera del sistema estricto de FastAPI Users (como estaba) hasta que se registren.
    # Sí, mantenemos Guests como filas pero sin password.
    
    user = ClientesActivos(
        channel_type=ChannelEnum.widget,
        channel_user_id=credencial,
        credencial_externa=credencial,
        nombre_alias=f"Visitante {uuid_invitado[:6]}",
        session_token=secrets.token_urlsafe(32), # Legacy token for widget logic
        estado_ciclo=EstadoCicloCliente.invitado,
        email=f"guest_{uuid_invitado}@internal.chatgravity", # Dummy email to satisfy unique constraint if needed?
        hashed_password="guest_placeholder",
        is_active=True,
        is_verified=False
    )
    
    session.add(user)
    session.commit()
    session.refresh(user)
    
    return {
        "token": user.session_token, # Your widget uses this
        "rol": "guest",
        "nombre": user.nombre_alias,
        "user_id": user.id
    }

@router.get("/me")
async def get_current_user_token(
    authorization: str = Header(..., alias="Authorization"),
    session: Session = Depends(get_session)
):
    """Valida token personalizado (Guest/Legacy)."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Formato invalido")
    
    token = authorization.split(" ")[1]
    
    # Buscar en ClientesActivos por session_token
    statement = select(ClientesActivos).where(ClientesActivos.session_token == token)
    user = session.exec(statement).first()
    
    if not user:
        raise HTTPException(status_code=401, detail="Token invalido o expirado")
        
    return {
        "id_cliente": user.id,
        "nombre": user.nombre_alias,
        "role": "guest" if user.estado_ciclo == EstadoCicloCliente.invitado else "user",
        "channel_id": user.channel_user_id
    }

# ==============================================================================
# GOOGLE AUTH
# ==============================================================================
@router.post("/google")
async def login_google(
    request: GoogleLoginRequest, 
    authorization: Optional[str] = Header(None),
    session: Session = Depends(get_session)
):
    """Login/Registro con Google."""
    try:
        client_id = os.getenv("GOOGLE_CLIENT_ID")
        id_info = id_token.verify_oauth2_token(
            request.id_token, 
            google_requests.Request(), 
            audience=client_id
        )
    except ValueError:
        raise HTTPException(status_code=401, detail="Token de Google inválido")
        
    email = id_info.get("email")
    sub_google = id_info.get("sub")
    nombre = id_info.get("name")
    avatar = id_info.get("picture")
    
    statement = select(ClientesActivos).where(ClientesActivos.email == email)
    user_existente = session.exec(statement).first()
    
    nuevo_token = secrets.token_urlsafe(32)
    
    if user_existente:
        user_existente.session_token = nuevo_token # Legacy support
        user_existente.avatar_url = avatar
        user_existente.ultima_actividad = datetime.now()
        if not user_existente.credencial_externa:
             user_existente.credencial_externa = f"google_{sub_google}"
        session.add(user_existente)
        session.commit()
    else:
        # Create new compatible user
        user_existente = ClientesActivos(
            channel_type=ChannelEnum.widget,
            channel_user_id=f"google_{sub_google}",
            credencial_externa=f"google_{sub_google}",
            email=email,
            nombre_alias=nombre,
            avatar_url=avatar,
            session_token=nuevo_token,
            estado_ciclo=EstadoCicloCliente.activo,
            hashed_password=None, 
            is_active=True,
            is_verified=True # Google trusted
        )
        session.add(user_existente)
        session.commit()
        
    return {
        "token": nuevo_token,
        "rol": "registered",
        "nombre": user_existente.nombre_alias,
        "avatar": avatar,
        "user_id": user_existente.id
    }

# ==============================================================================
# ADMIN AUTH (MANUAL / SEPARATE TABLE)
# ==============================================================================
from src.database.models import DirectorioEmpleados, RolEmpleado

@router.post("/admin/setup")
async def setup_admin(session: Session = Depends(get_session)):
    """Inicializa el superadmin desde ENV."""
    admin_email = os.getenv("ADMIN_EMAIL")
    admin_pass = os.getenv("ADMIN_PASSWORD")
    
    if not admin_email or not admin_pass:
        return {"status": "skipped", "reason": "No env vars"}
    
    existing = session.exec(select(DirectorioEmpleados).where(DirectorioEmpleados.email == admin_email)).first()
    if existing:
        # Update password AND invalidate old sessions
        existing.password_hash = get_password_hash(admin_pass)
        existing.current_session_token = None # Kill all sessions
        existing.esta_activo = True
        session.add(existing)
        session.commit()
        print(f"👑 Super Admin Updated & Sessions Killed: {admin_email}")
        return {"status": "updated", "email": admin_email}
        
    new_admin = DirectorioEmpleados(
        email=admin_email,
        password_hash=get_password_hash(admin_pass),
        nombre_real="Super Admin",
        rol_acceso=RolEmpleado.admin,
        esta_activo=True,
        current_session_token=None
    )
    session.add(new_admin)
    session.commit()
    print(f"👑 Super Admin Created: {admin_email}")

    # --- SEED AI AGENT ---
    ai_email = "ai_agent@internal.system"
    ai_agent = session.exec(select(DirectorioEmpleados).where(DirectorioEmpleados.email == ai_email)).first()
    if not ai_agent:
        new_ai = DirectorioEmpleados(
            email=ai_email,
            password_hash=get_password_hash(secrets.token_urlsafe(16)), # Random pass
            nombre_real="JustiBot (AI)",
            rol_acceso=RolEmpleado.soporte_nivel_1,
            esta_activo=True,
            current_session_token=None
        )
        session.add(new_ai)
        session.commit()
        print(f"🤖 AI Agent Employee Created: {ai_email}")
    
    return {"status": "setup_completed", "admin": admin_email, "ai": ai_email}

@router.post("/admin/login")
async def admin_login(request: LoginRequest, session: Session = Depends(get_session)):
    """Login para empleados/admins con sesión única."""
    user = session.exec(select(DirectorioEmpleados).where(DirectorioEmpleados.email == request.email)).first()
    
    if not user or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Credenciales de administrador inválidas")
        
    if not user.esta_activo:
        raise HTTPException(status_code=403, detail="Cuenta desactivada")

    # Generate secure token and store it
    new_token = f"admin_sf_{secrets.token_urlsafe(32)}"
    user.current_session_token = new_token
    session.add(user)
    session.commit()
    
    return {
        "token": new_token,
        "name": user.nombre_real,
        "role": user.rol_acceso
    }

@router.get("/admin/me")
async def admin_me(
    authorization: str = Header(..., alias="Authorization"),
    session: Session = Depends(get_session)
):
    """Valida el token de admin contra la BD."""
    if not authorization.startswith("Bearer admin_sf_"):
        raise HTTPException(status_code=401, detail="Formato de token inválido")
    
    token = authorization.split(" ")[1]
    
    # Check against DB
    user = session.exec(select(DirectorioEmpleados).where(DirectorioEmpleados.current_session_token == token)).first()
    
    if not user:
         raise HTTPException(status_code=401, detail="Sesión inválida o expirada")
         
    return {"status": "authenticated", "role": user.rol_acceso}
