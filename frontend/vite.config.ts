import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { loadEnv } from 'vite'
import { defineConfig } from 'vitest/config'

const envDir = fileURLToPath(new URL('../', import.meta.url))

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, envDir, 'THINKFIRST_')
  const port = Number(env.THINKFIRST_WEB_PORT || 3000)
  const target = env.THINKFIRST_API_TARGET
  const proxy = target ? { '/api': { target }, '/health': { target } } : undefined

  return {
    envDir,
    plugins: [react()],
    server: { port, strictPort: true, proxy },
    preview: { port, strictPort: true, proxy },
    test: {
      environment: 'jsdom',
      include: ['src/**/*.test.tsx'],
    },
  }
})
