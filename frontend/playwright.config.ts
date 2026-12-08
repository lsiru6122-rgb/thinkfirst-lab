import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'

const api = 'http://127.0.0.1:8011'
const web = 'http://127.0.0.1:4173'
const runningSite = process.env.THINKFIRST_E2E_BASE_URL

export default defineConfig({
  testDir: './tests/e2e',
  workers: 1,
  timeout: 100_000,
  expect: { timeout: 15_000 },
  reporter: 'list',
  use: {
    baseURL: runningSite || web,
    viewport: { width: 1366, height: 768 },
    launchOptions: { executablePath: process.env.THINKFIRST_CHROMIUM },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: runningSite ? undefined : [
    {
      command: 'uv run --locked --project ../backend uvicorn --app-dir ../backend app.main:app --host 127.0.0.1 --port 8011',
      env: { THINKFIRST_DATABASE: join(tmpdir(), `thinkfirst-browser-${process.pid}.sqlite3`) },
      url: `${api}/health`,
    },
    {
      command: 'npm run preview -- --host 127.0.0.1',
      env: { THINKFIRST_API_TARGET: api, THINKFIRST_WEB_PORT: '4173' },
      url: web,
    },
  ],
})
