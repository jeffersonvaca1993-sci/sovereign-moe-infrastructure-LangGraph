// panelDeAdministracionDeChat/src/services/api.js
/**
 * Cliente API para comunicarse con Brain
 */

// Usamos ruta relativa para que el Proxy de Vite (o Nginx en prod) maneje la redirección.
// En desarrollo: localhost:3000/api -> brain:8000/api
// En producción: midominio.com/api -> brain:8000/api
// Usamos ruta relativa por defecto. El Tunnel/Ingress se encarga de rutear /api al Brain.
const BRAIN_URL = '';

// Helper para Headers
const getHeaders = () => {
    const token = localStorage.getItem('admin_token');
    return {
        'Content-Type': 'application/json',
        'Authorization': token ? `Bearer ${token}` : ''
    };
};

export const api = {
    /**
     * Obtiene lista de conversaciones activas
     */
    async getConversations(status = null) {
        const params = status ? `?status=${status}` : '';
        const response = await fetch(`${BRAIN_URL}/api/v2/conversations${params}`);
        if (!response.ok) throw new Error('Error fetching conversations');
        return response.json();
    },

    /**
     * Obtiene mensajes de una conversación
     */
    async getMessages(conversationId, limit = 50) {
        const response = await fetch(`${BRAIN_URL}/api/v2/conversations/${conversationId}/messages?limit=${limit}`);
        if (!response.ok) throw new Error('Error fetching messages');
        return response.json();
    },

    /**
     * Envía respuesta a una conversación
     */
    async sendReply(conversationId, content, senderType = 'agent') {
        const response = await fetch(`${BRAIN_URL}/api/v2/conversations/${conversationId}/reply`, {
            method: 'POST',
            headers: getHeaders(), // <--- AUTH HEADERS ADDED
            body: JSON.stringify({ content, sender_type: senderType })
        });
        if (!response.ok) throw new Error('Error sending reply');
        return response.json();
    },

    /**
     * Gestión de Etiquetas (Server-Side)
     */
    async addTag(conversationId, tag) {
        const response = await fetch(`${BRAIN_URL}/api/v2/conversations/${conversationId}/tags`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ tag })
        });
        if (!response.ok) throw new Error('Error adding tag');
        return response.json();
    },

    async removeTag(conversationId, tag) {
        const response = await fetch(`${BRAIN_URL}/api/v2/conversations/${conversationId}/tags/${tag}`, {
            method: 'DELETE'
        });
        if (!response.ok) throw new Error('Error removing tag');
        return response.json();
    },

    async assignMode(conversationId, mode) {
        const response = await fetch(`${BRAIN_URL}/api/v2/conversations/${conversationId}/assign_mode`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ mode }) // 'auto' | 'manual'
        });
        if (!response.ok) throw new Error('Error assigning mode');
        return response.json();
    }
};

export default api;
