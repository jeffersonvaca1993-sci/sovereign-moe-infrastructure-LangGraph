import React, { useState, useEffect, useRef } from 'react';
import { Send, Paperclip } from 'lucide-react';

// Usar Proxy WS (igual que admin)
const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const GATEWAY_URL = `${protocol}//${window.location.host}`; // Uses the same origin proxy -> brain

export default function ChatWidget() {
    const [socket, setSocket] = useState(null);
    const [messages, setMessages] = useState([
        { id: 1, sender: 'bot', content: 'Bienvenido a Justicia Inteligente. ¿En qué puedo ayudarte hoy?', timestamp: new Date() }
    ]);
    const [input, setInput] = useState("");
    const [isConnected, setIsConnected] = useState(false);

    // Temporary client ID generator (until full Auth)
    const [clientId] = useState(() => "guest_" + Math.random().toString(36).substr(2, 9));
    const messagesEndRef = useRef(null);

    useEffect(() => {
        // Connect to WebSocket
        const ws = new WebSocket(`${GATEWAY_URL}/ws/${clientId}`);

        ws.onopen = () => {
            console.log('✅ Connected to Gateway');
            setIsConnected(true);
        };

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'message') {
                const inboundMsg = {
                    id: Date.now(),
                    sender: 'bot',
                    content: data.content,
                    timestamp: new Date()
                };
                setMessages(prev => [...prev, inboundMsg]);
            }
        };

        ws.onclose = () => {
            console.log('❌ Disconnected');
            setIsConnected(false);
        };

        setSocket(ws);

        return () => {
            ws.close();
        };
    }, [clientId]);

    // Auto-scroll
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages]);

    const handleSend = () => {
        if (!input.trim() || !socket) return;

        // Optimistic UI update
        const userMsg = {
            id: Date.now(),
            sender: 'user',
            content: input,
            timestamp: new Date()
        };
        setMessages(prev => [...prev, userMsg]);

        // Send to Gateway
        socket.send(JSON.stringify({
            type: 'message',
            content: input,
            attachments: [] // TODO: Handle file uploads
        }));

        setInput("");
    };

    const handleKeyPress = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    };

    return (
        <div className="flex flex-col h-[600px] w-full max-w-2xl mx-auto bg-white rounded-xl shadow-2xl overflow-hidden border border-gray-100">
            {/* Header */}
            <div className="bg-slate-900 text-white p-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                    <div className={`w-3 h-3 rounded-full ${isConnected ? 'bg-green-400' : 'bg-red-400'}`} />
                    <h2 className="font-semibold text-lg">Asistente Legal</h2>
                </div>
                <span className="text-xs text-slate-400">V2.0 Alpha</span>
            </div>

            {/* Messages Area */}
            <div className="flex-1 overflow-y-auto p-6 bg-slate-50 space-y-4">
                {messages.map((msg) => (
                    <div
                        key={msg.id}
                        className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
                    >
                        <div
                            className={`max-w-[80%] p-4 rounded-2xl shadow-sm ${msg.sender === 'user'
                                ? 'bg-blue-600 text-white rounded-br-none'
                                : 'bg-white text-slate-800 border border-gray-100 rounded-bl-none'
                                }`}
                        >
                            <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.content}</p>
                            <span className={`text-[10px] block mt-2 opacity-70 ${msg.sender === 'user' ? 'text-blue-100' : 'text-slate-400'}`}>
                                {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                            </span>
                        </div>
                    </div>
                ))}
                <div ref={messagesEndRef} />
            </div>

            {/* Input Area */}
            <div className="p-4 bg-white border-t border-gray-100">
                <div className="flex items-end gap-2 bg-slate-50 p-2 rounded-xl border border-gray-200 focus-within:ring-2 focus-within:ring-blue-100 transition-all">
                    <button className="p-2 text-slate-400 hover:text-blue-600 transition-colors">
                        <Paperclip className="w-5 h-5" />
                    </button>

                    <textarea
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        onKeyDown={handleKeyPress}
                        placeholder="Escribe tu consulta legal aquí..."
                        className="flex-1 bg-transparent border-none focus:ring-0 resize-none max-h-32 text-slate-700 placeholder-slate-400 py-2.5"
                        rows="1"
                    />

                    <button
                        onClick={handleSend}
                        disabled={!input.trim() || !isConnected}
                        className="p-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-md hover:shadow-lg active:scale-95"
                    >
                        <Send className="w-5 h-5" />
                    </button>
                </div>
            </div>
        </div>
    );
}
