import React, { useState, useEffect } from 'react';
import LawyerInterface from './LawyerInterface';
import LoginPage from './components/LoginPage';

// Nota: ChatWidget (el chat del cliente) está en ./components/ChatWidget.jsx.
// Esta app renderiza por defecto la Interfaz del Abogado (Chatwoot Replacement).

function App() {
    const [isAuthenticated, setIsAuthenticated] = useState(false);
    const [isLoading, setIsLoading] = useState(true);

    useEffect(() => {
        // Simular chequeo de sesión
        const token = localStorage.getItem('admin_token');
        if (token) {
            setIsAuthenticated(true);
        }
        setIsLoading(false);
    }, []);

    const handleLogin = (userData) => {
        localStorage.setItem('admin_token', userData.token);
        setIsAuthenticated(true);
    };

    const handleLogout = () => {
        localStorage.removeItem('admin_token');
        setIsAuthenticated(false);
    };

    if (isLoading) return <div>Cargando...</div>;

    if (!isAuthenticated) {
        return <LoginPage onLogin={handleLogin} />;
    }

    return (
        <LawyerInterface />
    );
}

export default App;
```
