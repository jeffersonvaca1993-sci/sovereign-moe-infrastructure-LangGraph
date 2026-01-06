// panelDeAdministracionDeChat/src/services/api.js
/**
 * Cliente API para comunicarse con Brain
 */

const BRAIN_URL = import.meta.env.VITE_BRAIN_URL || 'http://localhost:8000';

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
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ content, sender_type: senderType })
        });
        if (!response.ok) throw new Error('Error sending reply');
        return response.json();
    }
};

export default api;
