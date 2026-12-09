import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { randomUUID } from 'node:crypto'
import { chromium, expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

const realRunner = process.env.THINKFIRST_E2E_REAL === '1'
const evidence = process.env.THINKFIRST_EVIDENCE_DIR

async function capture(page: Page, filename: string) {
  if (!evidence) return
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: join(evidence, filename), fullPage: true })
}

async function openEditor(page: Page) {
  await page.goto('/practice/binary-search')
  const editor = page.locator('.monaco-editor')
  await expect(editor.locator('.view-lines')).toContainText('binary_search')
  return editor
}

async function replaceCode(page: Page, code: string) {
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write'])
  await page.evaluate((source) => navigator.clipboard.writeText(source), code)
  await page.locator('.monaco-editor').click({ position: { x: 135, y: 32 } })
  await page.keyboard.press('Control+a')
  await page.keyboard.press('Control+v')
}

test('首頁讀取 API，四類題目均顯示完整規格', async ({ page, request }) => {
  await page.goto('/')
  await expect(page.getByText('API 已連線', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: '瀏覽題庫' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '題庫' })).toBeVisible()
  await expect(page.locator('.problem-card')).toHaveCount(4)
  await capture(page, '01-catalog.png')
  const catalog = await (await request.get('/api/problems')).json()
  for (const { id, title } of catalog) {
    const response = await request.get(`/api/problems/${id}`)
    expect(response.status()).toBe(200)
    const detail = await response.json()
    expect(detail.starter_code).toContain(detail.function_name)
    expect(detail.public_cases.length).toBeGreaterThanOrEqual(3)
    expect(detail).not.toHaveProperty('hidden_cases')
    if (id === 'binary-search') {
      await page.getByRole('link', { name: new RegExp(title) }).click()
      await page.reload()
      await expect(page.getByRole('heading', { level: 1, name: title })).toBeVisible()
    }
  }
})

test('編輯、取消重設、確認重設，導師功能仍列為待開放', async ({ page }) => {
  const editor = await openEditor(page)
  await expect(page.getByRole('button', { name: '執行', exact: true })).toBeEnabled()
  await expect(page.getByRole('button', { name: '提交', exact: true })).toBeEnabled()
  await expect(page.getByRole('button', { name: '索取提示' })).toBeDisabled()
  await expect(page.getByRole('button', { name: '驗證預測' })).toBeDisabled()
  await editor.click({ position: { x: 145, y: 35 } })
  await page.keyboard.press('Control+End')
  await page.keyboard.insertText('# local edit')
  const reset = page.getByRole('button', { name: '重設' })
  await expect(editor.locator('.view-lines')).toContainText('local edit')
  page.once('dialog', (dialog) => dialog.dismiss())
  await reset.click()
  await expect(editor.locator('.view-lines')).toContainText('local edit')
  page.once('dialog', (dialog) => dialog.accept())
  await reset.click()
  await expect(editor.locator('.view-lines')).not.toContainText('local edit')
  await expect(reset).toBeDisabled()
})

test('真實 API 回報語法錯誤與行列', async ({ page }) => {
  await openEditor(page)
  await replaceCode(page, 'def binary_search(arr, target)\n    return 0\n')
  await page.getByRole('button', { name: '執行', exact: true }).click()
  await expect(page.getByText('Python 語法錯誤', { exact: true })).toBeVisible()
  await expect(page.getByText(/第 1 行，第 31 欄/)).toBeVisible()
  await page.getByRole('button', { name: '定位語法錯誤' }).click()
  await expect(page.locator('.monaco-editor .squiggly-error')).toBeVisible()
  await capture(page, '06-syntax.png')
})

test('匿名歷程在重新整理及關閉與重開同一瀏覽器後保留', async ({ baseURL, page }, testInfo) => {
  const profile = await mkdtemp(join(tmpdir(), 'thinkfirst-profile-'))
  const settings = { ...testInfo.project.use.launchOptions, baseURL }
  try {
    const first = await chromium.launchPersistentContext(profile, settings)
    try {
      const tab = await first.newPage()
      await openEditor(tab)
      await replaceCode(tab, 'def binary_search(arr, target)\n    return 0\n')
      await tab.getByRole('button', { name: '執行', exact: true }).click()
      await expect(tab.getByText('Python 語法錯誤', { exact: true })).toBeVisible()
      await tab.getByRole('link', { name: '學習歷程' }).click()
      await expect(tab.locator('tbody tr')).toContainText('語法錯誤')
      await tab.reload()
      await expect(tab.locator('tbody tr')).toContainText('語法錯誤')
    } finally {
      await first.close()
    }

    const reopened = await chromium.launchPersistentContext(profile, settings)
    try {
      const tab = await reopened.newPage()
      await tab.goto('/history')
      await expect(tab.locator('tbody tr')).toContainText('語法錯誤')
      await tab.route('**/api/history', (route) => route.fulfill({
        status: 401,
        json: { code: 'UNAUTHENTICATED', message: '請先建立登入階段。' },
      }))
      await tab.reload()
      await expect(tab.getByRole('alert')).toHaveText('請先建立登入階段。')
      await tab.unroute('**/api/history')
      await tab.reload()
      await expect(tab.locator('tbody tr')).toContainText('語法錯誤')
    } finally {
      await reopened.close()
    }

    await page.goto('/history')
    await expect(page.getByRole('heading', { name: '暫無學習紀錄' })).toBeVisible()
  } finally {
    await rm(profile, { recursive: true, force: true })
  }
})

test('從舊版原分頁接回匿名歷程後，新分頁可讀取原紀錄', async ({ page, request, context }) => {
  const anonymous = await request.post('/api/auth/anonymous')
  expect(anonymous.status()).toBe(201)
  const { token } = await anonymous.json() as { token: string }
  const headers = { Authorization: `Bearer ${token}` }
  const session = await request.post('/api/sessions', {
    headers,
    data: { problem_id: 'binary-search', request_id: randomUUID() },
  })
  expect(session.status()).toBe(201)
  const { session_id } = await session.json() as { session_id: string }
  const run = await request.post(`/api/sessions/${session_id}/run`, {
    headers,
    data: { code: 'def binary_search(arr, target)\n    return -1\n', request_id: randomUUID() },
  })
  expect(run.status()).toBe(200)
  expect((await run.json()).status).toBe('syntax_error')

  await page.goto('/')
  await page.evaluate((legacyToken) => sessionStorage.setItem('thinkfirst.student-token', legacyToken), token)
  await page.getByRole('link', { name: '學習歷程' }).click()
  await expect(page.locator('tbody tr')).toContainText('語法錯誤')
  const newTab = await context.newPage()
  await newTab.goto('/history')
  await expect(newTab.locator('tbody tr')).toContainText('語法錯誤')
})

test('窄螢幕鍵盤切換分頁，教師與新學生歷程維持空狀態', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/practice/binary-search')
  const panels = page.getByRole('tablist', { name: '練習室面板' })
  await panels.getByRole('tab', { name: '題目' }).focus()
  await page.keyboard.press('ArrowRight')
  await expect(panels.getByRole('tab', { name: '編輯器' })).toBeFocused()
  await expect(page.getByRole('heading', { name: '程式碼編輯器' })).toBeVisible()
  await capture(page, '08-mobile.png')
  await page.keyboard.press('End')
  await expect(page.getByRole('heading', { name: 'AI 導師' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
  await page.getByRole('link', { name: '學習歷程' }).click()
  await expect(page.getByRole('heading', { name: '暫無學習紀錄' })).toBeVisible()
  await page.getByRole('link', { name: '教師端' }).click()
  await expect(page.getByRole('heading', { name: '暫無班級資料' })).toBeVisible()
})

test('瀏覽器無法連線時顯示錯誤', async ({ page }) => {
  await openEditor(page)
  await page.route('**/api/sessions/*/run', (route) => route.abort('failed'))
  await page.getByRole('button', { name: '執行', exact: true }).click()
  await expect(page.getByRole('region', { name: '除錯結果' }).getByRole('alert')).toContainText('無法連線至 API')
  await expect(page.getByRole('button', { name: '執行', exact: true })).toBeEnabled()
  await capture(page, '07-connection-error.png')
})

test('Docker 執行、候選行、真實追蹤及提交後的紀錄', async ({ page }) => {
  test.skip(!realRunner, 'requires the qualified Docker runner')
  await openEditor(page)
  await page.getByRole('button', { name: '執行', exact: true }).click()
  const single = page.locator('.case-results li').filter({ hasText: '單元素命中' })
  await expect(single).toContainText('實際回傳-1')
  await expect(single).toContainText('預期回傳0')
  await capture(page, '02-run.png')

  await page.getByRole('tab', { name: 'AST 候選行' }).click()
  await expect(page.getByText(/候選風險 · 第 4 行/)).toBeVisible()
  await page.getByRole('button', { name: '定位第 4 行' }).click()
  await expect(page.locator('.monaco-editor .squiggly-warning')).toBeVisible()
  await capture(page, '03-ast.png')

  await page.getByRole('tab', { name: '變數追蹤' }).click()
  const condition = page.getByText('假（False）', { exact: true })
  for (let count = 0; count < 7 && !await condition.isVisible(); count++) {
    await page.getByRole('button', { name: '下一步' }).click()
  }
  await expect(condition).toBeVisible()
  await expect(page.locator('.trace-values')).toContainText('left')
  await capture(page, '04-trace.png')

  const solution = new URL('../../../problems/private/solutions/binary-search.py', import.meta.url)
  await replaceCode(page, await readFile(solution, 'utf8'))
  const submission = page.waitForResponse((response) =>
    response.url().endsWith('/submit') && response.request().method() === 'POST', { timeout: 55_000 })
  await page.getByRole('button', { name: '提交', exact: true }).click()
  const submitted = await (await submission).json()
  expect(submitted.status, JSON.stringify(submitted.syntax_error)).toBe('passed')
  await expect(page.getByText('提交通過，練習已完成')).toBeVisible()
  await expect(page.getByText('提交總計 8／8 通過')).toBeVisible()
  expect(await page.locator('.case-results li').count()).toBe(3)
  await page.getByRole('link', { name: '學習歷程' }).click()
  await expect(page.getByRole('row').filter({ hasText: '提交' })).toContainText('8／8')
  await capture(page, '05-history.png')
})

test('無限迴圈由 Docker 終止並顯示逾時', async ({ page }) => {
  test.skip(!realRunner, 'requires the qualified Docker runner')
  await openEditor(page)
  await replaceCode(page, 'def binary_search(arr, target):\n    while True: pass\n')
  await page.getByRole('button', { name: '執行', exact: true }).click()
  await expect(page.locator('.result-message')).toContainText('執行逾時', { timeout: 42_000 })
  await expect(page.getByText(/已終止本次測資/).first()).toBeVisible()
  await capture(page, '09-timeout.png')
})
