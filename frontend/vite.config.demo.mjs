// TEMPORARY local demo config for Milestone 3 browser verification (ClinicFlow).
// Serves the ClinicFlow frontend on port 5175 and proxies /api to the local
// ClinicFlow backend on port 8010 (which is bound to the disposable test DB).
// Existing vite.config.ts is intentionally untouched.
import { fileURLToPath, URL } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5175,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
    },
  },
})
