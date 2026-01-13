import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
    Send, Search, Plus, X, ShieldAlert, CheckCheck,
    Lock, Unlock, Bot, User, Tag
} from 'lucide-react';
import api from './services/api';
// import useAdminWebSocket from './hooks/useAdminWebSocket'; // INLINED to fix crash

// --- UTILIDADES ---
const getInitials = (name) => name ? name.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase() : "UNK";
const formatTime = (d) => d ? new Date(d).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";

// --- COMPONENTES UI ---
const TagBadge = ({ label, onDelete }) => (
    <span className="text-[10px] px-2 py-0.5 bg-blue-50 text-blue-700 border border-blue-200 rounded-full flex items-center gap-1">
        {label}
        <button onClick={onDelete} className="hover:text-red-600"><X size={10} /></button>
    </span>
);

// Construir URL de WebSocket dinámica basada en el host actual (para usar el Proxy)
const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const BRAIN_WS_URL = `${protocol}//${window.location.host}`; // e.g. wss://chat.sci-vacasantana.org

export default function LawyerInterface({ onLogout }) {
    // Datos y Selección
    const [chats, setChats] = useState([]);
    const [selectedChat, setSelectedChat] = useState(null);
    const [messages, setMessages] = useState([]);

    // Estados de UI
    const [inputText, setInputText] = useState('');
    const [loadingMsgs, setLoadingMsgs] = useState(false);
    const [isAiThinking, setIsAiThinking] = useState(false); // <--- NUEVO: BLOQUEO
    const [searchTerm, setSearchTerm] = useState('');

    // Safety check log
    console.log("LawyerInterface State -> Chats:", chats, "Selected:", selectedChat);

    const messagesEndRef = useRef(null);
    const adminToken = localStorage.getItem('admin_token') || "token_temporal_admin";

    // --- CARGA INICIAL ---
    const fetchConversations = useCallback(async () => {
        try {
            const data = await api.getConversations();
            console.log("Fetched conversations:", data);
            if (Array.isArray(data)) {
                setChats(data);
            } else {
                console.error("API did not return an array:", data);
                setChats([]);
            }
        } catch (e) {
            console.error("Error loading conversations:", e);
            setChats([]);
        }
    }, [selectedChat]);

    useEffect(() => { fetchConversations(); }, []);

    // --- CARGA MENSAJES Y ETIQUETAS ---
    useEffect(() => {
        if (!selectedChat) return;
        const loadDetails = async () => {
            setLoadingMsgs(true);
            try {
                // Mensajes
                const msgs = await api.getMessages(selectedChat.id);
                setMessages(Array.isArray(msgs) ? msgs : []);
            } catch (e) {
                console.error(e);
                setMessages([]);
            }
            finally { setLoadingMsgs(false); }
        };
        loadDetails();
        // Inicializar estado de bloqueo según el modo del chat
        setIsAiThinking(selectedChat?.status === 'active');
    }, [selectedChat?.id]);

    // --- WEBSOCKET HANDLER (INLINED) ---
    // Ref para evitar stale closures dentro del WebSocket event listener
    const handleWsEventRef = useRef(null);

    const handleWsEvent = useCallback((event) => {
        console.log("WS Event:", event);
        if (event.conversation_id !== selectedChat?.id) {
            fetchConversations(); // Actualizar inbox si llega mensaje a otro chat
            return;
        }

        if (event.event === 'new_message') {
            // 1. Mostrar mensaje IA
            setMessages(prev => [...prev, {
                id: Date.now(),
                sender_type: event.sender_type,
                content: event.preview,
                created_at: new Date().toISOString(),
                author_name: event.author_name, // NEW
                author_role: event.author_role  // NEW
            }]);

            // 2. DESBLOQUEAR UI si respondió la IA
            if (event.sender_type === 'agent') {
                setIsAiThinking(false);
            }
        } else if (event.event === 'tags_updated') {
            // Actualizar etiquetas en tiempo real
            setSelectedChat(prev => ({ ...prev, tags: event.tags }));
            fetchConversations(); // Actualizar lista lateral
        }
    }, [selectedChat, fetchConversations]);

    // Mantener la ref actualizada con la última versión de la función handleWsEvent
    useEffect(() => {
        handleWsEventRef.current = handleWsEvent;
    }, [handleWsEvent]);

    // Hook de conexión WebSocket (Inlined UseEffect)
    useEffect(() => {
        if (!adminToken) return;
        let ws;
        let pingInterval;
        let reconnectTimer;

        const connect = () => {
            // Usar la URL correcta
            const wsUrl = `${BRAIN_WS_URL}/ws/admin?token=${adminToken}`;
            console.log("Connecting WS to:", wsUrl);

            try {
                ws = new WebSocket(wsUrl);

                ws.onopen = () => {
                    console.log('🔌 Admin WS Connected');
                    pingInterval = setInterval(() => {
                        if (ws.readyState === WebSocket.OPEN) ws.send('ping');
                    }, 30000);
                };

                ws.onmessage = (event) => {
                    if (event.data === 'pong') return;
                    try {
                        const data = JSON.parse(event.data);
                        // Llamar a la función a través de la ref para tener el scope actualizado
                        if (handleWsEventRef.current) {
                            handleWsEventRef.current(data);
                        }
                    } catch (e) { console.error('WS Parse Error', e); }
                };

                ws.onclose = () => {
                    console.log('🔌 Admin WS Closed');
                    clearInterval(pingInterval);
                    reconnectTimer = setTimeout(connect, 5000);
                };

                ws.onerror = (err) => console.error("WS Error", err);

            } catch (err) {
                console.error("WS Connection Failed", err);
                reconnectTimer = setTimeout(connect, 5000);
            }
        };

        connect();

        return () => {
            if (ws) ws.close();
            clearInterval(pingInterval);
            clearTimeout(reconnectTimer);
        };
    }, []); // Mount only once, use refs for updates


    // --- ACCIONES ---

    const handleSendMessage = async () => {
        if (!inputText.trim() || !selectedChat) return;

        const tempMsg = {
            id: Date.now(),
            sender_type: 'user', // Asumimos que el admin actúa como "humano" o inyecta
            content: inputText,
            created_at: new Date().toISOString()
        };

        // UI Optimista ELIMINADA para evitar duplicados y errores de etiqueta
        // setMessages(prev => [...prev, tempMsg]); 
        setInputText('');
        setIsAiThinking(true); // <--- BLOQUEAR INPUT MIENTRAS ENVIA

        try {
            // Usamos 'reply' con sender_type='agent' si el humano responde
            await api.sendReply(selectedChat.id, tempMsg.content, 'agent');
            setIsAiThinking(false);
        } catch (e) {
            alert("Error enviando");
            setIsAiThinking(false);
        }
    };

    // Agregar Etiqueta (Server Side)
    const handleAddTag = async () => {
        const tag = prompt("Nueva etiqueta (Ej: URGENTE, AUDITORIA):");
        if (!tag || !selectedChat) return;
        try {
            const res = await api.addTag(selectedChat.id, tag.toUpperCase());
            // Actualizar localmente rápido
            setSelectedChat(prev => ({ ...prev, tags: res.tags }));
        } catch (e) { alert(e.message); }
    };

    // Borrar Etiqueta
    const handleRemoveTag = async (tag) => {
        if (!confirm(`¿Quitar etiqueta ${tag}?`)) return;
        try {
            const res = await api.removeTag(selectedChat.id, tag);
            setSelectedChat(prev => ({ ...prev, tags: res.tags }));
        } catch (e) { alert(e.message); }
    };

    // Scroll al fondo
    useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

    // Filtrado Seguro
    const safeChats = Array.isArray(chats) ? chats : [];
    const filteredChats = safeChats.filter(c => c.client_name && c.client_name.toLowerCase().includes(searchTerm.toLowerCase()));

    return (
        <div className="flex h-screen bg-gray-50 font-sans text-slate-800">
            {/* SIDEBAR */}
            <div className="w-80 bg-white border-r flex flex-col">
                <div className="p-4 border-b bg-slate-50">
                    <h1 className="font-bold text-lg text-slate-700 mb-2">Inbox</h1>
                    <div className="relative">
                        <Search className="absolute left-2 top-2.5 text-gray-400" size={16} />
                        <input
                            className="w-full pl-8 pr-2 py-2 text-sm border rounded bg-white"
                            placeholder="Buscar..."
                            value={searchTerm}
                            onChange={e => setSearchTerm(e.target.value)}
                        />
                    </div>
                </div>
                <div className="flex-1 overflow-y-auto">
                    {filteredChats.map(chat => (
                        <div key={chat.id} onClick={() => setSelectedChat(chat)}
                            className={`p-3 border-b cursor-pointer hover:bg-slate-50 ${selectedChat?.id === chat.id ? 'bg-blue-50 border-l-4 border-l-blue-600' : ''}`}>
                            <div className="flex justify-between">
                                <span className="font-bold text-sm">{chat.client_name}</span>
                                <span className="text-xs text-gray-400">{formatTime(chat.updated_at)}</span>
                            </div>
                            <p className="text-xs text-gray-500 truncate mt-1">{chat.last_message}</p>
                            <div className="flex gap-1 mt-2 flex-wrap">
                                {(chat.tags || []).map(t => (
                                    <span key={t} className="text-[9px] px-1 bg-gray-100 border rounded">{t}</span>
                                ))}
                            </div>
                        </div>
                    ))}
                    {filteredChats.length === 0 && (
                        <div className="p-4 text-center text-gray-400 text-xs">No hay conversaciones</div>
                    )}
                </div>
                {/* LOGOUT FOOTER */}
                <div className="p-3 border-t bg-slate-50">
                    <button
                        onClick={onLogout}
                        className="w-full flex items-center justify-center gap-2 bg-red-100 text-red-700 hover:bg-red-200 py-2 rounded text-xs font-bold transition-colors"
                    >
                        <ShieldAlert size={14} />
                        Cerrar Sesión
                    </button>
                </div>
            </div>

            {/* CHAT MAIN */}
            <div className="flex-1 flex flex-col bg-[#e5ddd5]">
                {selectedChat ? (
                    <>
                        {/* HEADER */}
                        <div className="bg-slate-700 p-3 text-white flex justify-between items-center shadow">
                            <div className="flex items-center gap-3">
                                <div className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center font-bold">
                                    {getInitials(selectedChat.client_name)}
                                </div>
                                <div>
                                    <div className="font-bold text-sm">{selectedChat.client_name}</div>
                                    <div className="text-xs text-slate-300 opacity-80">ID: {selectedChat.client_id}</div>
                                </div>
                            </div>

                            {/* SELECTOR DE AGENTE (Modo de Control) */}
                            <div className="flex items-center gap-2">
                                <span className="text-[10px] uppercase font-bold text-slate-400">Agente Activo:</span>
                                <select
                                    className={`text-xs rounded font-bold px-2 py-1 border-none focus:ring-1 focus:ring-white/50 cursor-pointer transition-colors ${selectedChat.status === 'active'
                                        ? 'bg-green-500 text-white'  // JustiBot Active
                                        : 'bg-red-500 text-white'    // Human Active
                                        }`}
                                    value={selectedChat.status === 'active' ? 'auto' : 'manual'}
                                    onChange={async (e) => {
                                        const newMode = e.target.value; // 'auto' | 'manual'
                                        try {
                                            const label = newMode === 'auto' ? "🤖 JustiBot" : "👤 Humano";
                                            if (!confirm(`¿Cambiar agente responsable a ${label}?`)) return;

                                            // Llamada API
                                            await api.assignMode(selectedChat.id, newMode);

                                            // Actualización Optimista Local
                                            const newStatus = newMode === 'auto' ? 'active' : 'pending_human';
                                            setSelectedChat(prev => ({ ...prev, status: newStatus }));
                                            setIsAiThinking(newMode === 'auto'); // Bloquear si es automático
                                        } catch (err) {
                                            alert("Error cambiando modo: " + err.message);
                                        }
                                    }}
                                >
                                    <option value="auto" className="text-slate-800 bg-white">🤖 Agente IA (Automático)</option>
                                    <option value="manual" className="text-slate-800 bg-white">👨‍💼 Agente Humano (Manual)</option>
                                </select>
                            </div>
                        </div>

                        {/* MESSAGES */}
                        <div className="flex-1 overflow-y-auto p-4 space-y-3">
                            {messages.map(msg => {
                                const isAgent = ['agent', 'system'].includes(msg.sender_type);
                                const isIa = msg.author_role === 'ia';

                                return (
                                    <div key={msg.id} className={`flex ${isAgent ? 'justify-end' : 'justify-start'}`}>
                                        <div className={`max-w-[75%] p-3 rounded-lg text-sm shadow-sm ${isAgent ? 'bg-[#dcf8c6]' : 'bg-white'}`}>
                                            <div className="font-bold text-[10px] mb-1 opacity-50 flex items-center gap-1">
                                                {/* ICONO */}
                                                {!isAgent ? <User size={10} /> : (isIa ? <Bot size={10} /> : <User size={10} />)}

                                                {/* NOMBRE REAL */}
                                                {!isAgent ? "Usuario" : (msg.author_name || "Agente")}
                                            </div>
                                            <p className="whitespace-pre-wrap">{msg.content}</p>
                                            <div className="text-[9px] text-right mt-1 opacity-50">{formatTime(msg.created_at)}</div>
                                        </div>
                                    </div>
                                );
                            })}

                            {/* INDICADOR VISUAL DE IA PENSANDO */}
                            {isAiThinking && (
                                <div className="flex justify-end">
                                    <div className="bg-white/80 p-2 rounded-lg text-xs text-gray-500 flex items-center gap-2 italic">
                                        <Bot size={14} className="animate-bounce" />
                                        La IA está escribiendo...
                                    </div>
                                </div>
                            )}
                            <div ref={messagesEndRef} />
                        </div>

                        {/* INPUT AREA (LOCKED STATE) */}
                        <div className="bg-white p-3 border-t">
                            <div className={`flex gap-2 bg-gray-100 p-2 rounded-2xl border ${isAiThinking ? 'opacity-50 cursor-not-allowed' : ''}`}>
                                <textarea
                                    disabled={isAiThinking}
                                    value={inputText}
                                    onChange={e => setInputText(e.target.value)}
                                    placeholder={isAiThinking ? "Esperando respuesta de la IA..." : "Escribe un mensaje..."}
                                    className="flex-1 bg-transparent border-none focus:ring-0 resize-none text-sm disabled:cursor-not-allowed"
                                    rows={1}
                                    onKeyDown={e => {
                                        if (e.key === 'Enter' && !e.shiftKey) handleSendMessage();
                                    }}
                                />
                                <button
                                    disabled={isAiThinking}
                                    onClick={handleSendMessage}
                                    className={`p-2 rounded-full text-white transition-colors ${isAiThinking ? 'bg-gray-400' : 'bg-slate-700 hover:bg-slate-800'}`}
                                >
                                    {isAiThinking ? <Lock size={18} /> : <Send size={18} />}
                                </button>
                            </div>
                        </div>
                    </>
                ) : (
                    <div className="flex-1 flex items-center justify-center text-gray-400">Selecciona un chat</div>
                )}
            </div>

            {/* SIDEBAR DERECHO (TAGS) */}
            {selectedChat && (
                <div className="w-64 bg-white border-l p-4">
                    <div className="flex justify-between items-center mb-4">
                        <h3 className="text-xs font-bold uppercase text-gray-500 flex items-center gap-2">
                            <Tag size={12} /> Etiquetas
                        </h3>
                        <button onClick={handleAddTag} className="text-blue-600 hover:bg-blue-50 p-1 rounded">
                            <Plus size={14} />
                        </button>
                    </div>
                    <div className="flex flex-wrap gap-2">
                        {(selectedChat.tags || []).length === 0 && <span className="text-xs text-gray-400 italic">Sin etiquetas</span>}
                        {(selectedChat.tags || []).map(tag => (
                            <TagBadge key={tag} label={tag} onDelete={() => handleRemoveTag(tag)} />
                        ))}
                    </div>

                    <div className="mt-8 p-3 bg-yellow-50 rounded border border-yellow-100 text-[10px] text-yellow-800">
                        <p className="font-bold mb-1">🤖 Automatización:</p>
                        <p>Agregar la etiqueta <b>"AUDITORIA"</b> activará automáticamente al Agente Auditor en el backend.</p>
                    </div>
                </div>
            )}
        </div>
    );
}
