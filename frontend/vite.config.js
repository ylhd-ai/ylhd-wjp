import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'url'

export default defineConfig({
  plugins: [vue()],
  root: fileURLToPath(new URL('.', import.meta.url)),
  server: {
    fs: { strict: false },
    port: 3000,
    proxy: { '/api': 'http://localhost:8000' }
  },
  build: { outDir: 'dist' }
})