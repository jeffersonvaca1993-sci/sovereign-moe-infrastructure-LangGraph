// panelDeAdministracionDeChat/src/hooks/useAdminWebSocket.js
/**
 * Hook para conexión WebSocket con Brain
 * Recibe notificaciones en tiempo real de nuevos mensajes
 */
import { useState, useEffect, useCallback, useRef } from 'react';

const BRAIN_WS_URL = import.meta.env.VITE_BRAIN_WS_URL || 'ws://localhost:8000';

export function useAdminWebSocket(employeeToken, onEvent) {
    const [connected, setConnected] = useState(false);
    const wsRef = useRef(null);
    const reconnectTimeoutRef = useRef(null);

    const connect = useCallback(() => {
        if (!employeeToken) return;

        const ws = new WebSocket(`${BRAIN_WS_URL}/ws/admin?token=${employeeToken}`);
        wsRef.current = ws;

        ws.onopen = () => {
            console.log('🔌 Admin WebSocket conectado');
            setConnected(true);

            // Ping periódico
            const pingInterval = setInterval(() => {
                if (ws.readyState === WebSocket.OPEN) {
                    ws.send('ping');
                }
            }, 30000);
            ws._pingInterval = pingInterval;
        };

        ws.onmessage = (event) => {
            if (event.data === 'pong') return;

            try {
                const data = JSON.parse(event.data);
                console.log('📩 Evento recibido:', data);
                onEvent?.(data);
            } catch (e) {
                console.error('Error parsing WS message:', e);
            }
        };

        ws.onclose = () => {
            console.log('🔌 Admin WebSocket desconectado');
            setConnected(false);
            clearInterval(ws._pingInterval);

            // Reconectar después de 5 segundos
            reconnectTimeoutRef.current = setTimeout(connect, 5000);
        };

        ws.onerror = (error) => {
            console.error('WebSocket error:', error);
        };

    }, [employeeToken, onEvent]);

    useEffect(() => {
        connect();

        return () => {
            if (wsRef.current) {
                wsRef.current.close();
            }
            if (reconnectTimeoutRef.current) {
                clearTimeout(reconnectTimeoutRef.current);
            }
        };
    }, [connect]);

    return { connected };
}

export default useAdminWebSocket;
