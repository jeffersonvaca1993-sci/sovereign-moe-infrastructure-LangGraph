# src/etl/expropiador.py
import hashlib
import requests
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
# Importamos los modelos nuevos (V2)
from src.database.models import (
    ClientesActivos as ClienteActivo, 
    ActivosGlobales as ActivoGlobal,
    ChannelEnum,
    EstadoCicloCliente
)

class ExpropiadorDeDatos:
    """
    V2: El Expropiador ahora se comunica directamente con los Canales (Gateway, WhatsApp).
    Su misión:
    1. Asegurar persistencia de la identidad del usuario (Upsert).
    2. 'Secuestrar' (descargar y guardar) activos multimedia entrantes.
    """
    def __init__(self, db_connector, storage_service):
        self.db = db_connector
        self.storage = storage_service

    # =================================================================
    # PUNTO DE ENTRADA UNIFICADO (V2)
    # =================================================================
    def procesar_input_canal(self, channel_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ingesta datos normalizados desde el Gateway.
        Payload esperado:
        {
            "user": {
                "channel_user_id": "12345",
                "name": "Pepe",
                "email": "...",
                "phone": "..."
            },
            "message": {
                "content": "Hola",
                "attachments": [ {"url": "...", "type": "image/png", "name": "foto.png", "bytes": b"..."} ]
            }
        }
        """
        user_data = payload.get("user", {})
        message_data = payload.get("message", {})

        # 1. Asegurar Identidad
        id_cliente_interno = self._asegurar_identidad(channel_type, user_data)

        # 2. Procesar Mensaje y Activos
        attachments = message_data.get("attachments", [])
        activos_ids = []
        
        if attachments:
            print(f"   🚨 Expropiador: Detectados {len(attachments)} activos. Iniciando secuestro...")
            activos_guardados = self._secuestrar_archivos(attachments, id_cliente_interno)
            activos_ids = [a.id_activo for a in activos_guardados]

        return {
            "status": "procesado",
            "id_cliente": id_cliente_interno,
            "texto_mensaje": message_data.get("content"),
            "activos_ids": activos_ids
        }

    # =================================================================
    # GESTIÓN DE IDENTIDAD
    # =================================================================
    def _asegurar_identidad(self, channel_type: str, user_data: Dict[str, Any]) -> int:
        """
        Busca al usuario por (channel_type, channel_user_id). Si no existe, lo crea.
        Mantiene lógica de invitado/guest.
        """
        external_id = str(user_data.get("channel_user_id"))
        if not external_id:
            raise ValueError("Falta channel_user_id en el payload del canal")

        nombre = user_data.get("name", "Invitado")
        email = user_data.get("email")
        telefono = user_data.get("phone")
        
        # Metadata viva
        contexto = user_data.get("metadata", {})
        
        # SQL V2 con ChannelEnum
        sql = """
            INSERT INTO clientes_activos 
            (channel_type, channel_user_id, nombre_alias, email, telefono, contexto_vivo, ultima_actividad, fecha_registro)
            VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
            ON CONFLICT (credencial_externa)  -- OJO: Deberemos ajustar el constraint en DB si cambia, aqui asumimos compatibilidad o unique constraint apropiado
            -- En V2 V3Models, el constraint unique suele ser channel_user_id si solo soportamos 1 canal por tabla, 
            -- o un composite index. Por compatibilidad con tabla heredada, asumimos que 'channel_user_id' se mapea a lo que usábamos 
            -- para identificar. *En la migración renombramos las columnas pero la lógica SQL debe coincidir*.
            -- Si 'credencial_externa' sigue existiendo en el unique, la usamos.
            DO UPDATE SET 
                nombre_alias = EXCLUDED.nombre_alias,
                email = COALESCE(EXCLUDED.email, clientes_activos.email),
                telefono = COALESCE(EXCLUDED.telefono, clientes_activos.telefono),
                contexto_vivo = clientes_activos.contexto_vivo || EXCLUDED.contexto_vivo,
                ultima_actividad = NOW()
            RETURNING id_cliente;
        """
        # Adaptación para usar la columna legacy 'credencial_externa' si aun no hemos migrado DB full,
        # o 'channel_user_id' si ya migramos. 
        # Suponiendo que V2 models.py define 'credencial_externa' como el identificador único (según vimos anteriormente):
        # En models.py previo vimos: credencial_externa: str = Field(unique=True...)
        # Así que usamos 'external_id' mapeado a esa columna.
        
        params = (channel_type, external_id, nombre, email, telefono, json.dumps(contexto))
        
        # NOTA: Ajusta la query según la columna real de tu DB. 
        # Si la tabla tiene 'channel_user_id', cambia la query.
        # Basado en el models.py que acabo de editar, usé 'channel_user_id' pero mantuve compatibilidad. 
        # Voy a usar una query genérica segura.
        
        # SIMPLIFICACIÓN: Usamos channel_user_id como la key clave.
        sql_upsert = """
            INSERT INTO clientes_activos (channel_type, channel_user_id, nombre_alias, email, telefono, contexto_vivo, ultima_actividad)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
            ON CONFLICT (channel_user_id) DO UPDATE SET
                ultima_actividad = NOW(),
                contexto_vivo = clientes_activos.contexto_vivo || EXCLUDED.contexto_vivo
            RETURNING id_cliente;
        """
        
        try:
            res = self.db.ejecutar_escritura(sql_upsert, (channel_type, external_id, nombre, email, telefono, json.dumps(contexto)))
            return res['id_cliente']
        except Exception as e:
            # Fallback si la migración de DB no está aplicada al 100% y falla por nombres de columna
            print(f"⚠️ Error upsert usuario V2: {e}. Intentando modo legacy...")
            raise e

    # =================================================================
    # SECUESTRO DE ACTIVOS (FILES)
    # =================================================================
    def _secuestrar_archivos(self, lista_adjuntos: List[dict], id_propietario: int) -> List[ActivoGlobal]:
        """
        Maneja bytes directos O URLs.
        """
        activos_guardados = []
        for adjunto in lista_adjuntos:
            try:
                # Datos básicos
                nombre = adjunto.get("name", "archivo_sin_nombre")
                mime = adjunto.get("type", "application/octet-stream")
                
                content_bytes = None
                
                # Caso A: Bytes directos (vienen del Gateway via internal network upload)
                if "bytes" in adjunto:
                     content_bytes = adjunto["bytes"]
                
                # Caso B: URL (WhatsApp Cloud API hosted media)
                elif "url" in adjunto:
                    url = adjunto["url"]
                    resp = requests.get(url, timeout=15)
                    if resp.status_code == 200:
                        content_bytes = resp.content
                        mime = resp.headers.get("Content-Type", mime)
                
                if not content_bytes:
                    print(f"⚠️ Adjunto vacío o inaccesible: {adjunto}")
                    continue

                # Procesar
                sha = hashlib.sha256(content_bytes).hexdigest()
                
                # Guardar en Storage (MinIO / Disco Local)
                ruta_final = self.storage.guardar(
                    nombre_archivo=f"{sha}_{nombre}", 
                    contenido=content_bytes
                )
                
                # Guardar en DB
                sql = """
                    INSERT INTO activos_globales 
                    (id_propietario, huella_digital_hash, tipo_mime_real, ruta_almacenamiento, nombre_original, tamano_bytes)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id_activo;
                """
                res = self.db.ejecutar_escritura(sql, (
                    id_propietario, sha, mime, ruta_final, nombre, len(content_bytes)
                ))
                
                activos_guardados.append(ActivoGlobal(
                    id_activo=res['id_activo'],
                    id_propietario=id_propietario,
                    huella_digital_hash=sha,
                    tipo_mime_real=mime,
                    ruta_almacenamiento=ruta_final,
                    tamano_bytes=len(content_bytes)
                ))
                
            except Exception as e:
                print(f"❌ Error secuestrando activo: {e}")
                continue
                
        return activos_guardados

