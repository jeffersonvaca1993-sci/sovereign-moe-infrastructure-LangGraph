```sql
-- Insertar Cliente de Prueba
INSERT INTO clientes_activos (id, nombre_alias, estado, telefono, extra_info, created_at, updated_at)
VALUES 
(1, 'Cliente Test', 'active', '+573001234567', '{"test": true}', NOW(), NOW())
ON CONFLICT (id) DO NOTHING;

-- Insertar Conversación
INSERT INTO conversations (id, client_id, status, created_at, updated_at)
VALUES (1, 1, 'active', NOW(), NOW(), '["NUEVO", "TEST"]'::jsonb)
ON CONFLICT (id) DO NOTHING;

-- Insertar Mensaje
INSERT INTO messages (conversation_id, sender_type, content, created_at)
VALUES (1, 'user', 'Hola, esto es una prueba de integración.', NOW())
ON CONFLICT DO NOTHING;
