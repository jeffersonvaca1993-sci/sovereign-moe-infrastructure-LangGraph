document.addEventListener('DOMContentLoaded', () => {
    const CONFIG = window.JustibotConfig;

    // UI Elements
    const launcher = document.getElementById('justibot-launcher');
    const container = document.getElementById('justibot-container');
    const closeBtn = document.getElementById('close-btn');
    const startScreen = document.getElementById('start-screen');
    const chatScreen = document.getElementById('chat-screen');
    const startBtn = document.getElementById('start-chat-btn');
    const nameInput = document.getElementById('user-name');
    const emailInput = document.getElementById('user-email');
    const messageInput = document.getElementById('message-input');
    const sendBtn = document.getElementById('send-btn');
    const messagesList = document.getElementById('messages-list');

    let ws = null;
    let clientId = localStorage.getItem('jb_client_id') || 'guest_' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('jb_client_id', clientId);

    let isChatOpen = false;

    // Toggle Visibility
    function toggleChat() {
        isChatOpen = !isChatOpen;
        container.classList.toggle('open', isChatOpen);
        if (isChatOpen && !ws) {
            connectWebSocket();
        }
    }

    launcher.addEventListener('click', toggleChat);
    closeBtn.addEventListener('click', toggleChat);

    // Initial Screen Logic (Optional in V2, maybe auto-start for guest)
    startBtn.addEventListener('click', () => {
        const name = nameInput.value.trim() || "Invitado";
        const email = emailInput.value.trim();

        // Save metadata locally or send in first handshake
        localStorage.setItem('jb_user_name', name);
        localStorage.setItem('jb_user_email', email);

        startScreen.classList.add('hidden');
        chatScreen.classList.remove('hidden');

        connectWebSocket();
    });

    // WebSocket Logic
    function connectWebSocket() {
        if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;

        console.log("Connecting to:", CONFIG.GATEWAY_WS_URL);
        ws = new WebSocket(`${CONFIG.GATEWAY_WS_URL}/ws/${clientId}`);

        ws.onopen = () => {
            console.log("✅ WebSocket Connected");
            addSystemMessage("Conectado con Justicia Inteligente.");

            // Check if we skipped start screen
            if (!startScreen.classList.contains('hidden')) {
                // Logic to potentially restore session?
            }
        };

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.type === 'message') {
                    addMessageToUI({ content: data.content, sender: 'bot' });
                }
            } catch (e) {
                console.error("Msg Parse Error", e);
            }
        };

        ws.onclose = () => {
            console.log("❌ WebSocket Disconnected");
            ws = null;
            // Auto reconnect logic could go here
        };
    }

    // Send Message
    function sendMessage() {
        const text = messageInput.value.trim();
        if (!text) return;

        if (!ws || ws.readyState !== WebSocket.OPEN) {
            alert("Conexión perdida. Reintentando...");
            connectWebSocket();
            return;
        }

        // UI
        addMessageToUI({ content: text, sender: 'user' });
        messageInput.value = '';

        // Network
        ws.send(JSON.stringify({
            type: 'message',
            content: text,
            // Attach metadata if strictly needed, or only on handshake
            metadata: {
                name: localStorage.getItem('jb_user_name')
            }
        }));
    }

    sendBtn.addEventListener('click', sendMessage);
    messageInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendMessage();
    });

    function addMessageToUI(msg) {
        const div = document.createElement('div');
        div.className = `message ${msg.sender === 'user' ? 'outgoing' : 'incoming'}`;
        div.innerText = msg.content;
        messagesList.appendChild(div);
        messagesList.scrollTop = messagesList.scrollHeight;
    }

    function addSystemMessage(text) {
        const div = document.createElement('div');
        div.className = "message system";
        div.style.textAlign = "center";
        div.style.fontSize = "0.8em";
        div.style.opacity = "0.7";
        div.innerText = text;
        messagesList.appendChild(div);
    }
});
