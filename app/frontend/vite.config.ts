import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // `bun --bun run dev` serves the pages with hot reload; the API still comes from uvicorn
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
