import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'
import { HistoryPage, TeacherPage } from './Records'

afterEach(cleanup)

describe('紀錄頁面', () => {
  it('顯示教師診斷空狀態', () => {
    render(<TeacherPage />)
    expect(screen.getByRole('heading', { name: '暫無班級資料' })).toBeTruthy()
    expect(screen.queryByText(/\d+\s*%/)).toBeNull()
  })

  it('從空的學習歷程連回題庫', async () => {
    render(<MemoryRouter><HistoryPage /></MemoryRouter>)
    expect(await screen.findByRole('heading', { name: '暫無學習紀錄' })).toBeTruthy()
    expect(screen.getByRole('link', { name: '前往題庫' }).getAttribute('href')).toBe('/problems')
  })
})
