import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: '/',
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    sourcemap: false,
    chunkSizeWarningLimit: 1000,
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'https://api.fikirogrencitoplulugu.org.tr',
        changeOrigin: true,
        secure: false,
        headers: {
          'Origin': 'https://app.fikirogrencitoplulugu.org.tr'
        }
      },
      '/app': {
        target: 'https://api.fikirogrencitoplulugu.org.tr',
        changeOrigin: true,
        secure: false,
      }
    }
  }
})
