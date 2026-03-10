# ChatGravity V2

Sistema para la automatización de asesoría legal utilizando IA Agéntica, LangGraph y RAG.

## 🚀 Estado Actual del Proyecto
**Fase de Desarrollo Activo: Refactorización y Eliminación de Chatwoot**

> [!IMPORTANT]

> Este repositorio no está diseñado como un producto final (Drop-in replacement) para producción inmediata. Funciona como un Laboratorio de Arquitectura donde se diseñaron y validaron paradigmas de ingeniería para sistemas de IA compuestos (Compound AI Systems).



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

### 4. **Redis (Cola de Mensajes)**
- **Rol**: Buffer de alta velocidad y gestión de colas.
- **Puerto**: `6379`
- **Función**: Maneja el "Debouncing" de mensajes (esperar a que el usuario termine de escribir) y colas de tareas asíncronas.

### 5. **Sistema de Identidad y Roles**
- **Modelo Unificado**: Tanto la IA ("JustiBot") como los humanos se tratan como empleados en `DirectorioEmpleados`.
- **Roles**:
  - `ia`: Agentes automatizados. Sus respuestas se generan vía LangGraph.
  - `admin`: Agentes humanos. Tienen acceso total al panel de control.
- **Auditoría**: La tabla `TransaccionesAgente` vincula cada mensaje `agent` con el empleado específico (IA o Humano) que lo generó.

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

## 📋 Próximos Pasos (En Progreso)
1.  **Expropiador**: Crear servicio para extraer texto de adjuntos (PDF/Imágenes) antes de pasarlos a la IA.
2.  **Integración del Panel**: Refinar la recepción de eventos en tiempo real.
3.  **Pruebas de Carga**: Verificar comportamiento de Redis con múltiples chats simultáneos.

## 📦 Ejecutar Localmente

```bash
# Iniciar el stack
docker-compose up --build
```
- **Brain**: http://brain:8000
- **Gateway**: http://gateway:8001
- **Panel Admin**: (Dev) http://panel:3000 | (Prod) http://brain:8000/admin
