import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { HistoryPage } from './Records'
import { TeacherPage } from './Teacher'

afterEach(() => {
  cleanup()
  localStorage.clear()
  sessionStorage.clear()
  vi.unstubAllGlobals()
})

describe('紀錄頁面', () => {
  it('教師未登入時顯示登入表單及空白統計', () => {
    render(<TeacherPage />)
    expect(screen.getByRole('heading', { name: '教師登入' })).toBeTruthy()
    expect(screen.getByLabelText('教師金鑰').getAttribute('type')).toBe('password')
    expect(screen.queryByText(/\d+\s*%/)).toBeNull()
  })

  it('從空的學習歷程連回題庫', async () => {
    render(<MemoryRouter><HistoryPage /></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: '暫無學習紀錄' })).toBeTruthy()
    expect(screen.getByRole('link', { name: '前往題庫' }).getAttribute('href')).toBe('/problems')
  })

  it('分開翻頁，讀取失敗時保留本頁並可重試', async () => {
    localStorage.setItem('thinkfirst.student-token', 'fixture-student')
    const run = { run_id: 'recent', problem_id: 'recent', ast_changed: null, mode: 'run', status: 'syntax_error',
      passed: 0, total: 0, finished_at: '2026-12-14T08:00:00+00:00' }
    const lesson = { session_id: 'session', request_id: 'a', kind: 'hint', stage: 'L1', problem_id: 'lesson',
      source: 'rules', created_at: run.finished_at }
    const first = { events: [run], learning_events: [lesson], next_run_cursor: 'recent', next_learning_cursor: 'a' }
    let retry = false
    vi.stubGlobal('fetch', (path: string) => {
      const url = new URL(path, 'http://fixture')
      if (url.pathname === '/api/problems') return Promise.resolve(Response.json([]))
      if (url.searchParams.has('before_learning')) {
        return Promise.resolve(Response.json({ ...first, learning_events: [{ ...lesson, request_id: 'b', stage: 'L2' }], next_learning_cursor: null }))
      }
      if (url.searchParams.has('before_run')) {
        if (!retry) {
          retry = true
          return Promise.reject(new Error('fixture disconnection'))
        }
        return Promise.resolve(Response.json({ ...first, events: [{ ...run, run_id: 'earlier', problem_id: 'earlier' }], next_run_cursor: null }))
      }
      return Promise.resolve(Response.json(first))
    })

    render(<MemoryRouter><HistoryPage /></MemoryRouter>)
    const runs = await screen.findByRole('region', { name: '執行與提交紀錄' })
    const lessons = screen.getByRole('region', { name: '提示與預測紀錄' })
    fireEvent.click(within(runs).getByRole('button', { name: '較早紀錄' }))
    expect(await within(runs).findByRole('alert')).toHaveProperty('textContent', '無法連線至 API，請確認後端服務再重試。')
    expect(within(runs).getByRole('link', { name: 'recent' })).toBeTruthy()
    fireEvent.click(within(runs).getByRole('button', { name: '重試載入較早紀錄' }))
    expect(await within(runs).findByRole('link', { name: 'earlier' })).toBeTruthy()
    expect(within(lessons).getByText('L1')).toBeTruthy()
    fireEvent.click(within(lessons).getByRole('button', { name: '較早紀錄' }))
    expect(await within(lessons).findByText('L2')).toBeTruthy()
    fireEvent.click(within(runs).getByRole('button', { name: '較新紀錄' }))
    expect(within(runs).getByRole('link', { name: 'recent' })).toBeTruthy()
    expect(within(lessons).getByText('L2')).toBeTruthy()
  })

  it.each([
    [{ answered: 0, correct: null, rate: null }, '尚未作答'],
    [{ answered: 2, correct: null, rate: null }, '樣本不足'],
    [{ answered: 3, correct: 0, rate: 0 }, '0%'],
  ])('教師可區分首答狀態 %j', async (predictions, label) => {
    sessionStorage.setItem('thinkfirst.teacher-token', 'fixture-teacher')
    const classInfo = { id: 'local', name: '測試班', members: 3, has_invite: false }
    vi.stubGlobal('fetch', (path: string) => {
      if (path === '/api/teacher/classes') return Promise.resolve(Response.json({ classes: [classInfo] }))
      if (path.startsWith('/api/teacher/summary')) return Promise.resolve(Response.json({
        classroom: classInfo, status: 'ready', minimum_learners: 3, counts: { learners: 3, sessions: 3 },
        outcomes: { completed: 3, completion_rate: 1, unassisted: 3, unassisted_rate: 1,
          effective_changes: 0, scores: { sessions: 0, mean: null }, predictions, hints: [], errors: [] },
      }))
      return Promise.resolve(Response.json([]))
    })
    render(<TeacherPage />)
    const title = await screen.findByText('預測首答正確率')
    expect(title.nextElementSibling?.textContent?.startsWith(label)).toBe(true)
  })
})
