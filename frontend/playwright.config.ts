import { defineConfig } from '@playwright/test'

const api = 'http://127.0.0.1:8011'
const web = 'http://127.0.0.1:4173'

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: true,
  reporter: 'list',
  use: {
    baseURL: web,
    viewport: { width: 1366, height: 768 },
    launchOptions: { executablePath: process.env.THINKFIRST_CHROMIUM },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: 'uv run --locked --project ../backend uvicorn --app-dir ../backend app.main:app --host 127.0.0.1 --port 8011',
      url: `${api}/health`,
    },
    {
      command: 'npm run preview -- --host 127.0.0.1',
      env: { THINKFIRST_API_TARGET: api, THINKFIRST_WEB_PORT: '4173' },
      url: web,
    },
  ],
})
