import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
    Send, Mic, Paperclip, Search, Phone, MoreVertical,
    Tag, X, FileText, Image as ImageIcon, Play, Pause,
    Check, CheckCheck, Clock, ShieldAlert, Filter, Plus,
    AlertCircle, Settings, Trash2, Edit2, Save, Wifi, WifiOff
} from 'lucide-react';
import api from './services/api';
import useAdminWebSocket from './hooks/useAdminWebSocket';

// --- COLORES PARA ETIQUETAS ---
const TAG_COLORS = [
    { name: 'Verde', class: 'bg-green-100 text-green-800 border-green-200' },
    { name: 'Amarillo', class: 'bg-yellow-100 text-yellow-800 border-yellow-200' },
    { name: 'Azul', class: 'bg-blue-100 text-blue-800 border-blue-200' },
    { name: 'Rojo', class: 'bg-red-100 text-red-800 border-red-200' },
    { name: 'Gris', class: 'bg-gray-100 text-gray-800 border-gray-200' },
    { name: 'Morado', class: 'bg-purple-100 text-purple-800 border-purple-200' },
];

const INITIAL_TAGS = [
    { id: 't1', name: 'Nuevo Caso', color: TAG_COLORS[0].class },
    { id: 't2', name: 'Documentos Pendientes', color: TAG_COLORS[1].class },
    { id: 't3', name: 'Pago Recibido', color: TAG_COLORS[2].class },
    { id: 't4', name: 'Urgente', color: TAG_COLORS[3].class },
    { id: 't5', name: 'Archivado', color: TAG_COLORS[4].class },
    { id: 't5', name: 'Archivado', color: TAG_COLORS[4].class },
];

const INITIAL_CHATS = [
    {
        id: 1,
        clientName: 'Juan Pérez',
        avatar: 'JP',
        time: '10:30 AM',
        unread: 2,
        status: 'active',
        lastMessage: 'Gracias, quedo atento a la confirmación.',
        tags: ['Nuevo Caso', 'Urgente']
    },
    {
        id: 2,
        clientName: 'Maria Rodríguez',
        avatar: 'MR',
        time: 'Yesterday',
        unread: 0,
        status: 'waiting_bot',
        lastMessage: '¿Cuáles son los requisitos para la demanda?',
        tags: ['Documentos Pendientes']
    },
    {
        id: 3,
        clientName: 'Carlos López',
        avatar: 'CL',
        time: 'Tuesday',
        unread: 5,
        status: 'active',
        lastMessage: 'Ya envié el comprobante de pago.',
        tags: ['Pago Recibido']
    }
];

const MOCK_MESSAGES = [
    { id: 1, sender: 'client', type: 'text', content: 'Hola, necesito ayuda con un caso laboral.', timestamp: '10:00 AM' },
    { id: 2, sender: 'lawyer', type: 'text', content: 'Claro Juan, cuéntame más detalles.', timestamp: '10:05 AM', status: 'read' },
    { id: 3, sender: 'client', type: 'text', content: 'Me despidieron injustificadamente ayer.', timestamp: '10:10 AM' },
    { id: 4, sender: 'lawyer', type: 'text', content: 'Entiendo. ¿Tienes tu carta de despido?', timestamp: '10:12 AM', status: 'read' },
    { id: 5, sender: 'client', type: 'image', content: 'https://via.placeholder.com/300', caption: 'Carta_Despido.jpg', timestamp: '10:15 AM' }
];

// --- COMPONENTES ---

const AudioMessage = ({ duration, sender }) => {
    const [playing, setPlaying] = useState(false);

    return (
        <div className={`flex items-center gap-3 p-2 rounded-lg min-w-[200px] ${sender === 'lawyer' ? 'bg-slate-700 text-white' : 'bg-gray-100'}`}>
            <button
                onClick={() => setPlaying(!playing)}
                className={`p-2 rounded-full ${sender === 'lawyer' ? 'bg-slate-600 hover:bg-slate-500' : 'bg-white hover:bg-gray-200 shadow-sm'}`}
            >
                {playing ? <Pause size={16} /> : <Play size={16} />}
            </button>
            <div className="flex flex-col flex-1">
                <div className={`h-1 rounded-full w-full mb-1 ${sender === 'lawyer' ? 'bg-slate-500' : 'bg-gray-300'}`}>
                    <div className={`h-full rounded-full w-1/3 ${sender === 'lawyer' ? 'bg-blue-400' : 'bg-slate-500'}`}></div>
                </div>
                <span className="text-xs opacity-80">{playing ? '0:12' : duration}</span>
            </div>
        </div>
    );
};

const FileMessage = ({ name, size, sender }) => (
    <div className={`flex items-center gap-3 p-3 rounded-lg border ${sender === 'lawyer' ? 'bg-slate-700 border-slate-600 text-white' : 'bg-white border-gray-200'}`}>
        <div className="p-2 bg-red-100 rounded text-red-600">
            <FileText size={20} />
        </div>
        <div className="flex flex-col">
            <span className="text-sm font-medium truncate max-w-[150px]">{name}</span>
            <span className="text-xs opacity-70">{size}</span>
        </div>
    </div>
);

// --- MODAL GESTOR DE ETIQUETAS ---
const TagManagerModal = ({ isOpen, onClose, tags, onUpdateTags }) => {
    const [editingId, setEditingId] = useState(null);
    const [tempName, setTempName] = useState('');
    const [newTagName, setNewTagName] = useState('');
    const [newTagColor, setNewTagColor] = useState(TAG_COLORS[5].class); // Default Morado

    if (!isOpen) return null;

    const handleStartEdit = (tag) => {
        setEditingId(tag.id);
        setTempName(tag.name);
    };

    const handleSaveEdit = (id) => {
        const updatedTags = tags.map(t => t.id === id ? { ...t, name: tempName } : t);
        onUpdateTags(updatedTags);
        setEditingId(null);
    };

    const handleDelete = (id) => {
        if (confirm('¿Seguro que deseas eliminar esta etiqueta?')) {
            onUpdateTags(tags.filter(t => t.id !== id));
        }
    };

    const handleCreate = () => {
        if (!newTagName.trim()) return;
        const newTag = {
            id: `t${Date.now()}`,
            name: newTagName,
            color: newTagColor
        };
        onUpdateTags([...tags, newTag]);
        setNewTagName('');
    };

    const handleColorChange = (tagId, colorClass) => {
        const updatedTags = tags.map(t => t.id === tagId ? { ...t, color: colorClass } : t);
        onUpdateTags(updatedTags);
    };

    return (
        <div className="absolute inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
            <div className="bg-white rounded-xl shadow-2xl w-full max-w-md overflow-hidden flex flex-col max-h-[90vh]">
                <div className="p-4 border-b border-gray-100 flex justify-between items-center bg-slate-50">
                    <h3 className="font-bold text-slate-700 flex items-center gap-2">
                        <Settings size={18} /> Gestionar Etiquetas
                    </h3>
                    <button onClick={onClose} className="text-gray-400 hover:text-gray-600">
                        <X size={20} />
                    </button>
                </div>

                <div className="p-4 overflow-y-auto flex-1">
                    {/* Crear Nueva */}
                    <div className="mb-6 bg-slate-50 p-3 rounded-lg border border-slate-100">
                        <label className="text-xs font-bold text-slate-500 uppercase mb-2 block">Crear Nueva Etiqueta</label>
                        <div className="flex gap-2 mb-2">
                            <input
                                type="text"
                                placeholder="Nombre etiqueta..."
                                className="flex-1 text-sm border border-gray-300 rounded px-2 py-1"
                                value={newTagName}
                                onChange={(e) => setNewTagName(e.target.value)}
                            />
                            <button
                                onClick={handleCreate}
                                disabled={!newTagName.trim()}
                                className="bg-slate-700 text-white px-3 py-1 rounded text-sm font-medium hover:bg-slate-800 disabled:opacity-50"
                            >
                                Crear
                            </button>
                        </div>
                        {/* Color Picker Simple */}
                        <div className="flex gap-1">
                            {TAG_COLORS.map((col, idx) => (
                                <button
                                    key={idx}
                                    onClick={() => setNewTagColor(col.class)}
                                    className={`w-6 h-6 rounded-full border-2 ${col.class.split(' ')[0]} ${newTagColor === col.class ? 'border-slate-600 scale-110' : 'border-transparent opacity-60 hover:opacity-100'}`}
                                    title={col.name}
                                />
                            ))}
                        </div>
                    </div>

                    {/* Lista Existente */}
                    <label className="text-xs font-bold text-slate-500 uppercase mb-2 block">Etiquetas Existentes</label>
                    <div className="space-y-2">
                        {tags.map(tag => (
                            <div key={tag.id} className="flex items-center gap-2 p-2 hover:bg-gray-50 rounded border border-transparent hover:border-gray-100 group">
                                {editingId === tag.id ? (
                                    <div className="flex items-center gap-2 flex-1">
                                        <input
                                            autoFocus
                                            type="text"
                                            className="flex-1 text-sm border border-blue-300 rounded px-2 py-1 outline-none"
                                            value={tempName}
                                            onChange={(e) => setTempName(e.target.value)}
                                        />
                                        <button onClick={() => handleSaveEdit(tag.id)} className="text-green-600 hover:text-green-800"><Save size={16} /></button>
                                    </div>
                                ) : (
                                    <>
                                        {/* Botón Circular de Color para cambiarlo rápido */}
                                        <div className="group/color relative">
                                            <div className={`w-3 h-3 rounded-full ${tag.color.split(' ')[0]} border border-gray-200 cursor-pointer`}></div>
                                            {/* Mini Color Picker on Hover (Simplificado: al hacer click cicla o abre menú, aquí solo visual) */}
                                        </div>

                                        <span className={`text-sm text-gray-700 flex-1 font-medium`}>{tag.name}</span>

                                        <div className="flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                                            <button onClick={() => handleStartEdit(tag)} className="p-1 text-blue-500 hover:bg-blue-50 rounded"><Edit2 size={14} /></button>
                                            <button onClick={() => handleDelete(tag.id)} className="p-1 text-red-500 hover:bg-red-50 rounded"><Trash2 size={14} /></button>
                                        </div>
                                    </>
                                )}
                            </div>
                        ))}
                    </div>
                </div>

                <div className="p-3 bg-gray-50 border-t border-gray-100 text-center">
                    <button onClick={onClose} className="text-sm text-slate-600 hover:text-slate-800 font-medium">Listo, volver al chat</button>
                </div>
            </div>
        </div>
    );
};

export default function LawyerInterface() {
    const [selectedChat, setSelectedChat] = useState(INITIAL_CHATS[0]);
    const [messages, setMessages] = useState(MOCK_MESSAGES);
    const [inputText, setInputText] = useState('');
    const [isRecording, setIsRecording] = useState(false);
    const [sidebarOpen, setSidebarOpen] = useState(true);

    // Estados para Filtros y Etiquetas
    const [filterStatus, setFilterStatus] = useState('all');
    const [searchTerm, setSearchTerm] = useState('');
    const [availableTags, setAvailableTags] = useState(INITIAL_TAGS);

    // Estado del Gestor de Etiquetas
    const [isTagManagerOpen, setIsTagManagerOpen] = useState(false);

    const messagesEndRef = useRef(null);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages]);

    const handleSendMessage = (e) => {
        e.preventDefault();
        if (!inputText.trim()) return;

        const newMessage = {
            id: messages.length + 1,
            sender: 'lawyer',
            type: 'text',
            content: inputText,
            timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
            status: 'sent'
        };

        setMessages([...messages, newMessage]);
        setInputText('');
    };

    const handleAttachment = () => {
        alert("Aquí abrirías el selector de archivos del sistema.");
    };

    const toggleTag = (chatId, tagName) => {
        const updatedTags = selectedChat.tags.includes(tagName)
            ? selectedChat.tags.filter(t => t !== tagName)
            : [...selectedChat.tags, tagName];

        setSelectedChat({ ...selectedChat, tags: updatedTags });
    };

    // --- LÓGICA DE FILTRADO ---
    const filteredChats = INITIAL_CHATS.filter(chat => {
        const matchesSearch = chat.clientName.toLowerCase().includes(searchTerm.toLowerCase()) ||
            chat.tags.some(tag => tag.toLowerCase().includes(searchTerm.toLowerCase()));

        if (filterStatus === 'unread') return matchesSearch && chat.unread > 0;
        if (filterStatus === 'waiting_bot') return matchesSearch && chat.status === 'waiting_bot';

        return matchesSearch;
    });

    return (
        <div className="flex h-screen bg-gray-50 font-sans text-slate-800 overflow-hidden relative">

            {/* --- MODAL GESTOR --- */}
            <TagManagerModal
                isOpen={isTagManagerOpen}
                onClose={() => setIsTagManagerOpen(false)}
                tags={availableTags}
                onUpdateTags={setAvailableTags}
            />

            {/* --- SIDEBAR IZQUIERDO --- */}
            <div className={`${sidebarOpen ? 'w-80 md:w-96' : 'w-0'} bg-white border-r border-gray-200 flex flex-col transition-all duration-300 relative z-10 shadow-sm`}>
                {/* Header Sidebar */}
                <div className="p-4 border-b border-gray-100 bg-slate-50 pb-2">
                    <div className="flex items-center justify-between mb-4">
                        <h1 className="font-bold text-slate-700 text-lg">Casos Activos</h1>
                        <div className="flex gap-2">
                            <button className="p-2 text-slate-500 hover:bg-slate-200 rounded-full" title="Filtrar">
                                <Filter size={18} />
                            </button>
                            <div className="w-8 h-8 bg-slate-200 rounded-full flex items-center justify-center text-slate-600 font-bold text-xs border border-slate-300">
                                AB
                            </div>
                        </div>
                    </div>

                    <div className="relative mb-3">
                        <Search className="absolute left-3 top-2.5 text-gray-400" size={16} />
                        <input
                            type="text"
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                            placeholder="Buscar cliente, caso o etiqueta..."
                            className="w-full pl-9 pr-4 py-2 bg-white border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-slate-500 transition-all"
                        />
                    </div>

                    <div className="flex gap-2 overflow-x-auto pb-2 scrollbar-hide">
                        {['all', 'unread', 'waiting_bot'].map(status => (
                            <button
                                key={status}
                                onClick={() => setFilterStatus(status)}
                                className={`whitespace-nowrap px-3 py-1 rounded-full text-xs font-medium transition-colors border ${filterStatus === status ? 'bg-slate-700 text-white border-slate-700' : 'bg-white text-slate-600 border-gray-300 hover:bg-gray-100'}`}
                            >
                                {status === 'all' ? 'Todos' : status === 'unread' ? 'No leídos' : 'Pendientes IA'}
                            </button>
                        ))}
                    </div>
                </div>

                <div className="flex-1 overflow-y-auto">
                    {filteredChats.length === 0 ? (
                        <div className="p-8 text-center text-gray-400">
                            <p className="text-sm">No se encontraron chats.</p>
                        </div>
                    ) : (
                        filteredChats.map((chat) => (
                            <div
                                key={chat.id}
                                onClick={() => setSelectedChat(chat)}
                                className={`p-4 border-b border-gray-50 cursor-pointer hover:bg-slate-50 transition-colors relative group ${selectedChat.id === chat.id ? 'bg-slate-100 border-l-4 border-l-slate-600' : 'border-l-4 border-l-transparent'}`}
                            >
                                <div className="flex justify-between items-start mb-1">
                                    <div className="flex items-center gap-3">
                                        <div className="w-10 h-10 rounded-full bg-slate-200 flex items-center justify-center text-slate-600 font-bold border border-slate-300">
                                            {chat.avatar}
                                        </div>
                                        <div className="overflow-hidden">
                                            <h3 className="font-semibold text-slate-800 truncate pr-2">{chat.clientName}</h3>
                                            <span className="text-[10px] text-gray-400 font-medium">{chat.time}</span>
                                        </div>
                                    </div>
                                    {chat.unread > 0 && (
                                        <span className="bg-red-500 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full min-w-[18px] text-center shadow-sm">
                                            {chat.unread}
                                        </span>
                                    )}
                                </div>

                                <p className="text-sm text-gray-600 truncate mb-2 pl-[52px] pr-2 opacity-90">
                                    {chat.status === 'waiting_bot' && <span className="text-blue-600 font-medium text-xs mr-1 inline-flex items-center gap-0.5"><AlertCircle size={10} /> IA:</span>}
                                    {chat.lastMessage}
                                </p>

                                <div className="flex gap-1 flex-wrap pl-[52px]">
                                    {chat.tags.map((tag, idx) => (
                                        <span key={idx} className="text-[10px] px-2 py-0.5 bg-white border border-gray-200 text-gray-500 rounded-full">
                                            {tag}
                                        </span>
                                    ))}
                                </div>
                            </div>
                        ))
                    )}
                </div>
            </div>

            {/* --- AREA CENTRAL DE CHAT --- */}
            <div className="flex-1 flex flex-col bg-[#e5ddd5] relative">
                <div className="bg-slate-700 p-3 md:p-4 flex justify-between items-center shadow-md z-20">
                    <div className="flex items-center gap-3 text-white">
                        <button className="md:hidden p-1" onClick={() => setSidebarOpen(!sidebarOpen)}>
                            <div className="space-y-1">
                                <div className="w-5 h-0.5 bg-white rounded-full"></div>
                                <div className="w-5 h-0.5 bg-white rounded-full"></div>
                                <div className="w-5 h-0.5 bg-white rounded-full"></div>
                            </div>
                        </button>
                        <div className="w-9 h-9 md:w-10 md:h-10 rounded-full bg-white/10 flex items-center justify-center font-bold border border-white/20">
                            {selectedChat.avatar}
                        </div>
                        <div>
                            <h2 className="font-bold text-sm md:text-base leading-tight">{selectedChat.clientName}</h2>
                            <span className="text-[10px] md:text-xs text-slate-300 flex items-center gap-1 opacity-80">
                                <ShieldAlert size={10} /> WhatsApp Cloud API • Encriptado
                            </span>
                        </div>
                    </div>
                    <div className="flex gap-3 text-slate-300">
                        <Search size={20} className="cursor-pointer hover:text-white transition-colors" />
                        <MoreVertical size={20} className="cursor-pointer hover:text-white transition-colors" />
                    </div>
                </div>

                <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-[url('https://user-images.githubusercontent.com/15075759/28719144-86dc0f70-73b1-11e7-911d-60d70fcded21.png')] bg-repeat">
                    {messages.map((msg) => (
                        <div key={msg.id} className={`flex ${msg.sender === 'lawyer' ? 'justify-end' : 'justify-start'}`}>
                            <div className={`max-w-[85%] md:max-w-[70%] rounded-lg p-2 md:p-3 shadow-sm relative text-sm md:text-base ${msg.sender === 'lawyer'
                                ? 'bg-[#dcf8c6] rounded-tr-none'
                                : 'bg-white rounded-tl-none'
                                }`}>
                                {msg.type === 'text' && <p className="text-gray-800 leading-relaxed whitespace-pre-wrap">{msg.content}</p>}

                                {msg.type === 'image' && (
                                    <div className="mb-1">
                                        <img src={msg.content} alt="Adjunto" className="rounded-lg max-h-60 object-cover w-full" />
                                        {msg.caption && <p className="text-sm mt-1">{msg.caption}</p>}
                                    </div>
                                )}

                                {msg.type === 'audio' && <AudioMessage duration={msg.duration} sender={msg.sender} />}

                                {msg.type === 'file' && <FileMessage name={msg.fileName} size={msg.fileSize} sender={msg.sender} />}

                                <div className="flex justify-end items-center gap-1 mt-1">
                                    <span className="text-[10px] text-gray-500 font-medium">{msg.timestamp}</span>
                                    {msg.sender === 'lawyer' && (
                                        <span className="text-blue-500">
                                            {msg.status === 'sent' && <Check size={14} />}
                                            {msg.status === 'delivered' && <CheckCheck size={14} />}
                                            {msg.status === 'read' && <CheckCheck size={14} className="text-blue-500" />}
                                        </span>
                                    )}
                                </div>
                            </div>
                        </div>
                    ))}
                    <div ref={messagesEndRef} />
                </div>

                <div className="bg-white p-2 md:p-3 border-t border-gray-200 flex items-end gap-2 z-20">
                    <button
                        onClick={handleAttachment}
                        className="p-2 md:p-3 text-gray-500 hover:bg-gray-100 rounded-full transition-colors"
                    >
                        <Paperclip size={22} />
                    </button>

                    <div className="flex-1 bg-gray-100 rounded-2xl flex items-center px-4 py-2 min-h-[45px]">
                        <textarea
                            value={inputText}
                            onChange={(e) => setInputText(e.target.value)}
                            placeholder="Escribe un mensaje..."
                            className="w-full bg-transparent border-none focus:ring-0 resize-none text-sm max-h-24 outline-none"
                            rows={1}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter' && !e.shiftKey) {
                                    e.preventDefault();
                                    handleSendMessage(e);
                                }
                            }}
                        />
                    </div>

                    {inputText.trim() ? (
                        <button
                            onClick={handleSendMessage}
                            className="p-3 bg-slate-700 text-white rounded-full hover:bg-slate-800 transition-transform transform active:scale-95 shadow-lg"
                        >
                            <Send size={20} />
                        </button>
                    ) : (
                        <button
                            onClick={() => setIsRecording(!isRecording)}
                            className={`p-3 rounded-full transition-all shadow-lg ${isRecording ? 'bg-red-500 text-white animate-pulse' : 'bg-slate-700 text-white hover:bg-slate-800'}`}
                        >
                            <Mic size={20} />
                        </button>
                    )}
                </div>
            </div>

            {/* --- SIDEBAR DERECHO: CONTEXTO Y ETIQUETAS --- */}
            <div className="w-80 bg-white border-l border-gray-200 hidden lg:flex flex-col overflow-y-auto z-10 shadow-lg">
                <div className="p-8 text-center border-b border-gray-100 bg-slate-50/50">
                    <div className="w-24 h-24 bg-white border-4 border-slate-100 rounded-full mx-auto flex items-center justify-center text-slate-500 text-2xl font-bold mb-4 shadow-sm">
                        {selectedChat.avatar}
                    </div>
                    <h2 className="text-xl font-bold text-slate-800">{selectedChat.clientName}</h2>
                    <p className="text-sm text-slate-500 font-medium mt-1">+593 99 123 4567</p>
                    <div className="flex justify-center gap-3 mt-4">
                        <button className="p-2 rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200" title="Llamar">
                            <Phone size={18} />
                        </button>
                        <button className="p-2 rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200" title="Buscar en Chat">
                            <Search size={18} />
                        </button>
                    </div>
                </div>

                <div className="p-6 border-b border-gray-100">
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider flex items-center gap-2">
                            <Tag size={14} /> Etiquetas Activas
                        </h3>
                        {/* BOTÓN NUEVO: GESTIONAR ETIQUETAS */}
                        <button
                            onClick={() => setIsTagManagerOpen(true)}
                            className="text-xs flex items-center gap-1 text-slate-600 hover:text-slate-900 font-medium bg-slate-100 hover:bg-slate-200 px-2 py-1 rounded transition-colors"
                            title="Agregar o Modificar Etiquetas"
                        >
                            <Settings size={12} /> Gestionar
                        </button>
                    </div>

                    <div className="flex flex-wrap gap-2">
                        {availableTags.map(tag => {
                            const isActive = selectedChat.tags.includes(tag.name);
                            return (
                                <button
                                    key={tag.id}
                                    onClick={() => toggleTag(selectedChat.id, tag.name)}
                                    className={`text-xs px-3 py-1.5 rounded-full border transition-all flex items-center gap-1 ${isActive
                                        ? `${tag.color} font-semibold ring-1 ring-offset-1 ring-gray-100 shadow-sm transform scale-105`
                                        : 'bg-white border-gray-200 text-gray-500 hover:border-gray-300 hover:bg-gray-50 opacity-80'
                                        }`}
                                >
                                    {isActive && <Check size={10} strokeWidth={3} />}
                                    {tag.name}
                                </button>
                            )
                        })}
                    </div>

                    <div className="mt-4 p-3 bg-blue-50 rounded-lg border border-blue-100">
                        <p className="text-[11px] text-blue-800 leading-tight">
                            <span className="font-bold block mb-1">🤖 Control del Bot:</span>
                            Usa el botón <b>"Gestionar"</b> para crear etiquetas como "Urgente" o "Archivado" que alerten a la IA.
                        </p>
                    </div>
                </div>

                <div className="p-6">
                    <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-4 flex items-center gap-2">
                        <FileText size={14} /> Archivos del Caso
                    </h3>
                    <ul className="space-y-3">
                        <li className="flex items-center gap-3 text-sm text-gray-600 hover:bg-gray-50 p-2 rounded-lg cursor-pointer border border-transparent hover:border-gray-100 transition-colors">
                            <div className="p-2 bg-purple-100 text-purple-600 rounded">
                                <ImageIcon size={16} />
                            </div>
                            <div className="overflow-hidden">
                                <p className="truncate font-medium text-slate-700">evidencia_001.jpg</p>
                                <p className="text-[10px] text-gray-400">2.4 MB • 10:15 AM</p>
                            </div>
                        </li>
                    </ul>
                </div>
            </div>

        </div>
    );
}
