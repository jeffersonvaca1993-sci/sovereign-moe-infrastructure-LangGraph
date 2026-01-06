// Configuración del Widget V2
const CONFIG = {
    // V2: El Widget se conecta por WebSocket al Gateway (mismo dominio)
    // WS_URL: se deduce del window.location o se fija si es externo.
    // Al estar servido desde 'justibot.sci...', usaremos wss://justibot.sci...

    GATEWAY_WS_URL: "wss://justibot.sci-vacasantana.org", // URL Pública

    // Identidad
    BOT_NAME: "Justicia Inteligente",
    WELCOME_MESSAGE: "Hola, soy tu asistente legal. ¿En qué puedo ayudarte?"
};

window.JustibotConfig = CONFIG;
