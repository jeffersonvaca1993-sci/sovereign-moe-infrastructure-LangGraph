# ChatGravity V2

Sistema para la automatización de asesoría legal utilizando IA Agéntica, LangGraph y RAG.

## 🚀 Estado Actual del Proyecto
**Fase de Desarrollo Activo: Refactorización y Eliminación de Chatwoot**

El proyecto está atravesando una refactorización mayor para simplificar la arquitectura y eliminar dependencias externas como Chatwoot. Estamos implementando un sistema de chat propio e integrado, con un Panel de Administración dedicado para agentes humanos.

### Cambios Clave
- **Arquitectura Simplificada**: Consolidado en 2 servicios principales (`Brain`, `Gateway`) + Base de Datos.
- **Chatwoot Eliminado**: Reemplazado por un Panel de Administración personalizado basado en React (`panelDeAdministracionDeChat`) conectado directamente al Brain.
- **Backend Unificado**: `Brain` ahora sirve como el backend central tanto para la lógica de IA como para las interfaces del Panel de Administración.
- **Gateway ("Portero")**: Dedicado exclusivamente a manejar conexiones públicas de clientes (Widget, Auth) y reenviarlas al Brain.

## 🏗 Arquitectura

### 1. **Brain (Núcleo de Inteligencia)**
- **Rol**: Backend Core, Orquestador de IA, Host del Admin.
- **Puerto**: `8000`
- **Tecnología**: FastAPI, LangGraph, SQLModel.
- **Características Clave**:
  - **Endpoints**: `/api/v2/brain/invoke` (IA), `/api/v2/conversations` (Historial), `/api/v2/conversations/{id}/reply` (Respuesta Agente).
  - **Tiempo Real**: `/ws/admin` WebSocket para notificar al Panel de Administración sobre nuevos mensajes.
  - **Persistencia**: PostgreSQL (Conversaciones, Mensajes, Vectores).
  - **Host**: Sirve el build estático del Panel de Administración en `/admin`.

### 2. **Gateway (Canales)**
- **Rol**: Punto de Entrada Público, Servidor del Widget, Proveedor de Auth.
- **Puerto**: `8001`
- **Tecnología**: FastAPI, WebSockets.
- **Características Clave**:
  - **Chat Cliente**: `/ws/chat` WebSocket para el widget público.
  - **Auth**: `/auth/login`, `/auth/google` (HTTPS).
  - **Widget**: Sirve el cliente HTML/JS desde `/widget`.

### 3. **PanelDeAdministracionDeChat**
- **Rol**: Interfaz para Agentes Humanos.
- **Tecnología**: React, Vite, TailwindCSS.
- **Función**: Permite a abogados/agentes humanos ver conversaciones, monitorear respuestas de la IA e intervenir manualmente.
- **Conexión**: Se conecta directamente a las APIs y WebSocket del `Brain` para máxima fidelidad de datos.

## 📂 Estructura del Proyecto

```
v2-Chat-gravity/
├── brain/                      # SERVICIO CORE
│   ├── src/endpoints/          # API REST y WebSockets
│   ├── src/graph/              # Flujo de IA con LangGraph
│   ├── src/rag_engine/         # Lógica RAG (Ingestor)
│   ├── src/database/           # SQLModels (pgvector)
│   └── main.py                 # Punto de Entrada de la Aplicación
│
├── channels/gateway/           # SERVICIO GATEWAY
│   ├── server/                 # Lógica Backend Privada (Auth, Proxy)
│   └── widget/                 # Assets Frontend Públicos (HTML, JS)
│
├── panelDeAdministracionDeChat/ # FUENTE ADMIN REACT
│   ├── src/LawyerInterface.jsx # UI Principal Admin
│   └── src/services/           # Conectores API
│
├── config/                     # Configuración Infraestructura (Tunnels)
└── docker-compose.yml          # Orquestación de Contenedores
```

## 📋 Próximos Pasos (Inmediato)
1.  **Persistencia en Gateway**: Actualizar Gateway para persistir mensajes de usuario en DB antes de reenviar al Brain (o asegurar que Brain lo maneje totalmente).
2.  **Integración del Panel**: Completar la conexión de `LawyerInterface.jsx` con los endpoints del Brain (actualmente en progreso).
3.  **Pruebas**: Verificar el flujo conversacional completo: Widget -> Gateway -> Brain -> Panel Admin.

## 📦 Ejecutar Localmente

```bash
# Iniciar el stack
docker-compose up --build
```
- **Brain**: http://brain:8000
- **Gateway**: http://gateway:8001
- **Panel Admin**: (Dev) http://panel:3000 | (Prod) http://brain:8000/admin
