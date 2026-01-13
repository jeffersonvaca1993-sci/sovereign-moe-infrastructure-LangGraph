# Mapa de Roles de Base de Datos - ChatGravity V2

Este documento detalla el propósito de cada tabla en la arquitectura, distinguiendo entre lo que **ya hace** y la **lógica futura** diseñada para escalar.

---

## 🟢 Núcleo de Identidad y Acceso

### 1. `ClientesActivos`
- **Rol:** Identidad unificada de usuarios (invitados, clientes registrados).
- **Lógica Actual:** Gestiona el login, tokens de sesión y creación de usuarios "Guest".
- **Futuro:** Vincular identidades de múltiples canales (email, teléfono) en un solo perfil.

### 2. `DirectorioEmpleados`
- **Rol:** Usuarios internos (Ventas, Soporte, Admins).
- **Lógica Actual:** Acceso al Panel de Administración.
- **Roles Activos:**
  - `admin`: Human Agents con acceso total.
  - `ia`: Agente Virtual ("JustiBot") tratado como empleado.

---

## 🟢 Núcleo de Conversación (Chat)

### 3. `Conversations`
- **Rol:** Contenedor de la sesión de chat.
- **Lógica Actual:** Agrupa mensajes y define el estado (activa/cerrada).
- **Futuro:** Manejo de "Hilos" o temas múltiples dentro de una misma sesión.

### 4. `Messages`
- **Rol:** El contenido crudo del chat.
- **Lógica Actual:** Almacena texto enviado por usuario y bot en tiempo real.
- **Futuro:** Soporte nativo para mensajes ricos (tarjetas, botones) más allá de texto.

---

## 🟠 Memoria y Auditoría (El "Cerebro")

### 5. `TransaccionesAgente`
- **Rol:** **Bitácora de Auditoría y Trazabilidad.**
- **Lógica Actual:** Registra **QUIÉN** (IA/Humano) respondió, **QUÉ** pensó (Razonamiento Técnico) y **CUÁL** fue el resultado.
- **Importancia:** Es la tabla clave para saber si un humano intervino o si fue un bot específico.
- **Estado:** Activa e integrada en el flujo principal (`main.py`).

---

## 🟣 Conocimiento y Archivos (RAG + Expropiación)

### 6. `BaseConocimiento`
- **Rol:** Memoria a largo plazo (Leyes, Reglamentos).
- **Lógica Actual:** Se llena automáticamente al inicio con el "Reglamento Transeúnte" (usando vectores reales o simulados).
- **Futuro:** Sincronización continua con documentos legales externos.

### 7. `ActivosGlobales` (Bóveda)
- **Rol:** **Almacén Físico de Archivos.**
- **Lógica Futura (Pendiente "Expropiador"):** Aquí se guardará el binario (PDF, JPG) cuando un usuario suba algo.
- **Agente Responsable:** Servicio de "Expropiación" (extraerá texto/virus scan antes de guardar).

### 8. `PunterosContexto`
- **Rol:** **Referencia Ligera para la IA.**
- **Lógica Futura:** En lugar de pasarle el PDF entero de 50MB a la IA, se le pasa un "Puntero" (ID 123: "Contrato de Alquiler resumido").
- **Conexión:** Une al `Cliente` con el `Activo` pre-procesado.

---

## 🟡 Datos Transitorios (Redis)

### 9. `chat:queue:{id}`
- **Rol:** Buffer de mensajes entrantes.
- **Función:** Acumula fragmentos de texto mientras el usuario escribe.

### 10. `chat:debounce:{id}`
- **Rol:** Temporizador de inactividad.
- **Función:** Define el silencio necesario (e.g., 3s) para considerar que el turno del usuario terminó.

---

## Resumen de Estado

| Tabla/Store | Estado | ¿Quién escribe? |
| :--- | :--- | :--- |
| **Identidad** | ✅ Activo | Auth Router |
| **Chat** | ✅ Activo | WebSocket / Brain |
| **Auditoría** | ✅ Activo | **Brain (`invoke`)** |
| **Conocimiento** | ✅ Activo | **Script de Inicio (`ingestor`)** |
| **Colas (Redis)** | ✅ Activo | **Brain (`QueueWorker`)** |
| **Archivos** | ⏳ Pendiente | **Agente Expropiador** |
