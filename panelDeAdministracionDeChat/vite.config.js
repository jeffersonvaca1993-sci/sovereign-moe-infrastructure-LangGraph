import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    allowedHosts: ['chat.sci-vacasantana.org'],
    hmr: {
      host: 'localhost',
      clientPort: 3000
    }
  }
})
