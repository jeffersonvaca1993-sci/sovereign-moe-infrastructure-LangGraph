import React, { useState, useEffect } from 'react';
import LawyerInterface from './LawyerInterface';
import LoginPage from './components/LoginPage';

// Nota: ChatWidget (el chat del cliente) está en ./components/ChatWidget.jsx.
// Esta app renderiza por defecto la Interfaz del Abogado (Chatwoot Replacement).

function App() {
    const [isAuthenticated, setIsAuthenticated] = useState(false);
    const [isLoading, setIsLoading] = useState(true);

    useEffect(() => {
        const validateSession = async () => {
            const token = localStorage.getItem('admin_token');
            if (token) {
                try {
                    // Gateway exposes /auth/admin/me (proxy to Brain)
                    // We need to use the full URL from config or relative if same host
                    const API_URL = import.meta.env.VITE_API_URL || "https://justibot.sci-vacasantana.org";

                    const response = await fetch(`${API_URL}/api/auth/admin/me`, {
                        headers: {
                            'Authorization': `Bearer ${token}`
                        }
                    });

                    if (response.ok) {
                        setIsAuthenticated(true);
                    } else {
                        // Backend rejected token -> Logout
                        console.warn("Session invalid or expired");
                        localStorage.removeItem('admin_token');
                    }
                } catch (e) {
                    console.error("Auth validation error:", e);
                    // Network error? Keep session or logout? Safest is logout or retry.
                    // For now, if we can't reach server, we can't trust token.
                    localStorage.removeItem('admin_token');
                }
            }
            setIsLoading(false);
        };

        validateSession();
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
        <LawyerInterface onLogout={handleLogout} />
    );
}

export default App;

