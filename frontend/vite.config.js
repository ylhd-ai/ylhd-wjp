import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'url'

const apiTarget = process.env.VITE_API_PROXY || 'http://localhost:8001'

export default defineConfig({
  plugins: [vue()],
  root: fileURLToPath(new URL('.', import.meta.url)),
  server: {
    fs: { strict: false },
    host: '0.0.0.0',
    port: 3000,
    proxy: { '/api': { target: apiTarget, changeOrigin: true } }
  },
  build: { outDir: 'dist' }
})