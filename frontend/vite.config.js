import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'url'

export default defineConfig({
  plugins: [vue()],
  root: fileURLToPath(new URL('.', import.meta.url)),
  server: {
    fs: { strict: false },
    host: '0.0.0.0',
    port: 3000,
    proxy: { '/api': 'http://backend:8001' }
  },
  build: { outDir: 'dist' }
})