import React, { useState, useEffect } from 'react';
import LawyerInterface from './LawyerInterface';
import LoginPage from './components/LoginPage';

// Nota: ChatWidget (el chat del cliente) está en ./components/ChatWidget.jsx.
// Esta app renderiza por defecto la Interfaz del Abogado (Chatwoot Replacement).

function App() {
    const [isAuthenticated, setIsAuthenticated] = useState(false);
    const [isLoading, setIsLoading] = useState(true);

    useEffect(() => {
        // Verificar token al inicio
        const token = localStorage.getItem('admin_token');
        if (token) {
            // Opcional: Validar token con el backend (GET /auth/admin/me)
            // Por ahora asumimos validez si existe para evitar latencia inicial,
            // pero el backend rechazará peticiones inválidas.
            setIsAuthenticated(true);
        }
        setIsLoading(false);
    }, []);

    const handleLogin = (userData) => {
        setIsAuthenticated(true);
    };

    const handleLogout = () => {
        localStorage.removeItem('admin_token');
        setIsAuthenticated(false);
    };

    if (isLoading) {
        return <div style={{ display: 'flex', justifyContent: 'center', marginTop: '50px' }}>Cargando...</div>;
    }

    if (!isAuthenticated) {
        return <LoginPage onLogin={handleLogin} />;
    }

    // Pasamos logout prop si LawyerInterface lo soporta, o simplemente renderizamos.
    // De momento LawyerInterface no tiene prop de logout en su firma original, 
    // pero podemos envolverlo o modificarlo luego.
    return (
        <LawyerInterface />
    );
}

export default App;
