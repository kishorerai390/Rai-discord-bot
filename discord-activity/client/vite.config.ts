import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  css: {
    postcss: {
      plugins: [],
    },
  },
  server: {
    port: 3000,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://localhost:3001',
        changeOrigin: true,
        ws: true,
      },
      // Direct proxy to Python Rai Community OS / Owner API (port 8080)
      '/bot-api': {
        target: 'http://localhost:8080',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/bot-api/, ''),
      },
    },
    // Allow Discord Activity proxy hosts
    allowedHosts: [
      'localhost',
      '127.0.0.1',
      '.discordsays.com',
      '.onrender.com',
      '.appdeploy.ai'
    ],
  },
});
