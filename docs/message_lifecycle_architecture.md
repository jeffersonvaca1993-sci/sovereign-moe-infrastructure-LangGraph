# Ciclo de Vida y Sincronización de Mensajes - ChatGravity V2

Este documento explica paso a paso cómo viaja un mensaje desde que un usuario "nace" hasta que la respuesta aparece sincronizada en todos los dispositivos.

---

## 🏗️ Fase 1: El Nacimiento (Identidad y Token)

Todo empieza cuando el widget carga.

1.  **Solicitud**: El frontend pide ser alguien (`POST /api/auth/guest`).
2.  **Brain**: La función `create_guest` genera un usuario en `ClientesActivos` y le asigna un `session_token` único (JWT o Hash).
3.  **Persistencia**: El navegador guarda este token. **Es la llave maestra.**
4.  **Conexión**: El Widget usa el token para abrir el WebSocket (`/ws/chat?token=X`). El Gateway valida el token con el Brain (`/me`) y, si es válido, abre el canal.

---

## 📨 Fase 2: El Mensaje (Transporte)

El usuario escribe "Hola".

1.  **Envío**: El Widget hace `POST /api/messages` al Gateway.
2.  **Proxy**: El Gateway recibe el mensaje, verifica el token y lo reenvía al Brain (`POST /api/v2/brain/invoke`).
3.  **Brain**: Recibe la solicitud.
    *   **Registro**: Inmediatamente guarda el mensaje en la tabla `Messages` con `sender_type='user'`.
    *   **Estado**: Marca la `Conversation` como "updated".

---

## ⏳ Fase 2.5: La Sala de Espera (Debounce con Redis)

El usuario suele escribir fragmentado: "Hola" ... [1s] ... "Ayuda". Para evitar que la IA responda al "Hola", implementamos una cola en Redis.

1.  **Encolado**: El Brain no procesa el mensaje de inmediato. Lo mete en una lista Redis: `queue:{conversation_id}`.
2.  **Temporizador**: Reinicia un contador ("debounce") de 3 segundos.
3.  **Procesador (Worker)**:
    *   Un proceso en segundo plano vigila.
    *   ¿Pasaron 3s sin nuevos mensajes? -> **SÍ**.
    *   **Fusión**: Toma todos los mensajes de la cola ("Hola", "Ayuda") y los une: "Hola. Ayuda".
    *   **Envío**: Pasa este mensaje unificado a la Fase 3 (El Cerebro).

---

## 🧠 Fase 3: El Cerebro (La Lógica de Selección)

Aquí ocurre la magia (y donde está la lógica pendiente).

1.  **Análisis**: El Brain ejecuta el grafo de LangGraph.
3.  **La Decisión de Control (The Switch)**:
    *   **Modo Automático ("JustiBot")**:
        *   Estado de conversación: `active`.
        *   El grafo se ejecuta y la IA genera una respuesta.
    *   **Modo Manual ("Humano")**:
        *   Estado de conversación: `pending_human`.
        *   **El Cable Roto**: La IA *detecta* este estado en el `invoke_brain` y **aborta** inmediatamente la generación de texto.
        *   El grafo devuelve un "silencio" controlado y el humano debe responder desde el Panel.

    > **Nota**: El cambio de modo se realiza vía el endpoint `POST /api/v2/conversations/{id}/assign_mode` con `{ mode: 'auto' | 'manual' }` desde el Panel de Administración (Selector de Agentes).

4.  **Respuesta**:
    *   Si es IA: Genera texto y lo guarda.
    *   Si es Humano: No genera texto. El sistema espera a que el humano envíe un mensaje vía `POST /reply` desde el Panel.
5.  **Auditoría**: Se guarda el resultado en `TransaccionesAgente`.

---

## 🔄 Fase 4: La Sincronización (Multi-Pantalla)

El sistema es "doble vía". Tiene que avisar al Usuario (Widget) y al Agente (Panel).

### A. Hacia el Usuario (Widget)
*   **Quién lo hace:** El `Gateway`.
*   **Cómo:** Al recibir la respuesta del Brain (Fase 2), el Gateway usa su memoria de WebSockets (`manager`) para encontrar la conexión del usuario y empujarle el mensaje: `{ type: "new_message", content: "Hola..." }`.
*   **Resultado:** El usuario ve la respuesta sin recargar.

### B. Hacia el Admin (Panel)
*   **Quién lo hace:** El `Brain`.
*   **Cómo:** Justo después de guardar en base de datos, el Brain usa su propio gestor de WebSockets (`admin_manager`) para radiar un evento a todos los empleados conectados: 
    ```json
    { 
      "event": "new_message", 
      "conversation_id": 123,
      "sender_type": "agent",
      "author_name": "JustiBot", 
      "author_role": "ia" 
    }
    ```
*   **Resultado:** El Panel de Administración muestra el mensaje nuevo en tiempo real con la **foto y nombre correctos** (sin esperar recarga).

---

## Resumen del Flujo de Datos

```mermaid
sequenceDiagram
    participant User as Widget (Usuario)
    participant GW as Gateway
    participant Brain
    participant DB as Postgres
    participant Admin as Panel (Humano)

    User->>GW: POST /messages ("Ayuda")
    GW->>Brain: invoke(msg)
    Brain->>DB: INSERT Message (User)
    Brain->>Admin: WS Event (Nuevo Mensaje)
    
    alt Estado es 'active' (JustiBot)
        Note over Brain: IA Genera Respuesta
        Brain->>DB: INSERT Message (IA Reply)
        Brain-->>GW: return "Respuesta IA"
        GW-->>User: WS Event (Respuesta IA)
    else Estado es 'pending_human' (Manual)
        Note over Brain: 🛑 Cable Roto (IA Stop)
        Brain-->>GW: return null
        Note over Admin: Humano escribe...
        Admin->>Brain: POST /reply
        Brain->>DB: INSERT Message (Agent)
        Brain-->>GW: return "Respuesta Humana" (via WS broadcast)
        GW-->>User: WS Event (Respuesta Humana)
    end
    
    rect rgb(240, 240, 240)
        Note left of Admin: Selector de Agente
        Admin->>Brain: POST /assign_mode (mode='manual')
        Brain->>DB: UPDATE Conversation (status='pending_human')
    end
```
