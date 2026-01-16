import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    allowedHosts: true, // Allow Docker/Tunnel hostname variations
    hmr: {
      clientPort: 443,
    },
    proxy: {
      '/api': {
        target: 'http://brain:8000',
        changeOrigin: true,
        secure: false,
      },
      '/ws': {
        target: 'ws://brain:8000',
        changeOrigin: true,
        ws: true,
        secure: false,
      }
    }
  },
  resolve: {
    dedupe: ['react', 'react-dom']
  }
})
