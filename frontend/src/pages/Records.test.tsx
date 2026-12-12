import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'
import { HistoryPage } from './Records'
import { TeacherPage } from './Teacher'

afterEach(cleanup)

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
})
