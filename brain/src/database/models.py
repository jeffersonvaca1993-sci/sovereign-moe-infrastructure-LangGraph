# src/database/models.py
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
from sqlmodel import SQLModel, Field, Relationship, Column
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import JSONB
from pgvector.sqlalchemy import Vector

# ==============================================================================
# ENUMS
# ==============================================================================

class ChannelEnum(str, Enum):
    widget = "widget"
    whatsapp = "whatsapp"
    telegram = "telegram"
    email = "email"

class MessageType(str, Enum):
    text = "text"
    audio = "audio"
    image = "image"
    file = "file"
    system = "system"

class MessageSender(str, Enum):
    user = "user"
    agent = "agent"
    human = "human" # Manual Agent
    system = "system"

class EstadoCicloCliente(str, Enum):
    invitado = "invitado" # Guest
    prospecto = "prospecto"
    activo = "activo"
    riesgo = "riesgo"
    baja = "baja"

class RolEmpleado(str, Enum):
    ia = "ia"
    admin = "admin"
    # Roles futuros simplificados
    # soporte_nivel_1 = "soporte_nivel_1"
    # ventas = "ventas"
    # auditor = "auditor"

class TipoActor(str, Enum):
    ia = "ia"
    empleado = "empleado"
    sistema = "sistema"

class TipoDesenlace(str, Enum):
    respuesta_ia = "respuesta_ia"
    escalada_humano = "escalada_humano"
    intervencion_humana = "intervencion_humana"
    nota_interna = "nota_interna"

# ==============================================================================
# TABLA A: IDENTIDAD DE CLIENTES (EXTERNO)
# ==============================================================================

class ClientesActivos(SQLModel, table=True):
    __tablename__ = "clientes_activos"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    
    # Identidad Externa (Generalizada)
    channel_type: ChannelEnum = Field(default=ChannelEnum.widget)
    channel_user_id: str = Field(index=True, nullable=False, description="ID externo (ej: uuid widget, tlf whatsapp)")
    credencial_externa: Optional[str] = Field(default=None, index=True, description="Credencial unificada (google_sub, etc)")
    
    # Datos Perfil
    nombre_alias: str = Field(default="Invitado")
    avatar_url: Optional[str] = Field(default=None, nullable=True)
    email: str = Field(index=True, unique=True, nullable=False)
    telefono: Optional[str] = Field(default=None, nullable=True)
    
    fecha_registro: datetime = Field(default_factory=datetime.now)
    contexto_vivo: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSONB))
    estado_ciclo: EstadoCicloCliente = Field(default=EstadoCicloCliente.invitado)
    # FastAPI Users Required Fields
    hashed_password: str = Field(nullable=False)
    is_active: bool = Field(default=True, nullable=False)
    is_superuser: bool = Field(default=False, nullable=False)
    is_verified: bool = Field(default=False, nullable=False)
    
    # Autenticación Session (Legacy/Custom)
    session_token: Optional[str] = Field(default=None, unique=True, nullable=True)
    
    # Relaciones
    activos: List["ActivosGlobales"] = Relationship(back_populates="propietario")
    transacciones: List["TransaccionesAgente"] = Relationship(back_populates="cliente")
    punteros: List["PunterosContexto"] = Relationship(back_populates="cliente")
    conversaciones: List["Conversation"] = Relationship(back_populates="cliente")

# ==============================================================================
# TABLA B: DIRECTORIO DE EMPLEADOS (INTERNO)
# ==============================================================================

class DirectorioEmpleados(SQLModel, table=True):
    __tablename__ = "directorio_empleados"

    id_empleado: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    password_hash: str = Field(nullable=False)
    nombre_real: str = Field(nullable=False)
    rol_acceso: RolEmpleado = Field(default=RolEmpleado.admin) # Fixed: soporte_nivel_1 removed
    esta_activo: bool = Field(default=True)
    current_session_token: Optional[str] = Field(default=None, index=True)

    # Relaciones
    transacciones_respondidas: List["TransaccionesAgente"] = Relationship(back_populates="empleado_responde")

# ==============================================================================
# TABLA C: BÓVEDA DE ACTIVOS (EXPROPIACIÓN)
# ==============================================================================

class ActivosGlobales(SQLModel, table=True):
    __tablename__ = "activos_globales"

    id_activo: Optional[int] = Field(default=None, primary_key=True)
    id_propietario: int = Field(foreign_key="clientes_activos.id", ondelete="CASCADE")
    huella_digital_hash: str = Field(nullable=False)
    tipo_mime_real: str = Field(nullable=False)
    ruta_almacenamiento: str = Field(nullable=False)
    nombre_original: Optional[str] = None
    tamano_bytes: Optional[int] = None
    creado_en: datetime = Field(default_factory=datetime.now)

    # Relaciones
    propietario: ClientesActivos = Relationship(back_populates="activos")

# ==============================================================================
# TABLA G: CONVERSACIONES (NUEVO CORE)
# ==============================================================================

class Conversation(SQLModel, table=True):
    __tablename__ = "conversations"

    id: Optional[int] = Field(default=None, primary_key=True)
    client_id: int = Field(foreign_key="clientes_activos.id")
    status: str = Field(default="active") # active, closed, pending_human
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    tags: List[str] = Field(default=[], sa_column=Column(JSONB))

    # Relaciones
    cliente: ClientesActivos = Relationship(back_populates="conversaciones")
    messages: List["Message"] = Relationship(back_populates="conversation")

# ==============================================================================
# TABLA H: MENSAJES (NUEVO CORE)
# ==============================================================================

class Message(SQLModel, table=True):
    __tablename__ = "messages"

    id: Optional[int] = Field(default=None, primary_key=True)
    conversation_id: int = Field(foreign_key="conversations.id", ondelete="CASCADE")
    sender_type: MessageSender = Field(default=MessageSender.user)
    message_type: MessageType = Field(default=MessageType.text)
    content: str = Field(nullable=True) # Texto o URL de archivo
    meta_data: Dict[str, Any] = Field(default={}, sa_column=Column(JSONB)) # Duración audio, caption imagen
    created_at: datetime = Field(default_factory=datetime.now)
    read_at: Optional[datetime] = None

    # Relaciones
    conversation: Conversation = Relationship(back_populates="messages")


# ==============================================================================
# TABLA D: MEMORIA TRANSACCIONAL (LEGACY / HISTORIAL PROFUNDO IA)
# ==============================================================================

class TransaccionesAgente(SQLModel, table=True):
    __tablename__ = "transacciones_agente"

    id_transaccion: Optional[int] = Field(default=None, primary_key=True) 
    id_cliente: int = Field(foreign_key="clientes_activos.id")
    fecha_cierre: datetime = Field(default_factory=datetime.now)
    tipo_actor_respuesta: TipoActor = Field(nullable=False)
    id_empleado_responde: Optional[int] = Field(default=None, foreign_key="directorio_empleados.id_empleado")
    tipo_desenlace: TipoDesenlace = Field(nullable=False)
    input_usuario: str = Field(nullable=False)
    output_respuesta: Optional[str] = None
    razonamiento_tecnico: Optional[str] = None
    intencion_detectada: Optional[str] = Field(default=None)
    
    # Vinculación con nuevo sistema de mensajería (Opcional, para trazabilidad)
    message_id: Optional[int] = Field(default=None, foreign_key="messages.id")

    # Relaciones
    cliente: ClientesActivos = Relationship(back_populates="transacciones")
    empleado_responde: Optional[DirectorioEmpleados] = Relationship(back_populates="transacciones_respondidas")

# ==============================================================================
# TABLA E: BASE DE CONOCIMIENTO (LEYES Y NORMAS)
# ==============================================================================

class BaseConocimiento(SQLModel, table=True):
    __tablename__ = "base_conocimiento"

    id_fragmento: Optional[int] = Field(default=None, primary_key=True)
    contenido_textual: str = Field(nullable=False)
    fuente_cita: Optional[str] = None
    categoria: Optional[str] = None
    vector_embedding: List[float] = Field(sa_column=Column(Vector(768)))
    ultima_actualizacion: datetime = Field(default_factory=datetime.now)

# ==============================================================================
# TABLA F: PUNTEROS DE CONTEXTO
# ==============================================================================

class PunterosContexto(SQLModel, table=True):
    __tablename__ = "punteros_contexto"

    id_puntero: Optional[int] = Field(default=None, primary_key=True)
    id_cliente: int = Field(foreign_key="clientes_activos.id", ondelete="CASCADE")
    sistema_origen: str = Field(nullable=False)
    id_externo_referencia: str = Field(nullable=False)
    resumen_corto: str = Field(nullable=False)
    uri_carga_datos: str = Field(nullable=False)
    creado_en: datetime = Field(default_factory=datetime.now)

    # Relaciones
    cliente: ClientesActivos = Relationship(back_populates="punteros")
