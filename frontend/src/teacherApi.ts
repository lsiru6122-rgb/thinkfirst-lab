import { requestApi, requestJson } from './api'
import type { ClassroomIdentity } from './api'

export type Classroom = ClassroomIdentity & { has_invite: boolean; members: number }
export type Filters = { problem_id: string; date_from: string; date_to: string }
export type Report = {
  classroom: ClassroomIdentity
  status: 'empty' | 'small_sample' | 'ready'
  minimum_learners: number
  counts: { learners: number; sessions: number }
  outcomes: {
    completed: number; completion_rate: number | null
    unassisted: number; unassisted_rate: number | null
    effective_changes: number
    scores: { sessions: number; mean: number | null }
    predictions: { answered: number; correct: number | null; rate: number | null }
    hints: { level: string; sessions: number }[]
    error_denominator: number
    errors: { id: string; label: string; sessions: number; rate: number; problems: { id: string; title: string; sessions: number }[] }[]
  } | null
}

function auth(token: string) {
  return { Authorization: `Bearer ${token}` }
}

export function loginTeacher(key: string) {
  return requestJson<{ token: string }>('/api/auth/teacher', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ key }),
  })
}

export function loadClasses(token: string, signal?: AbortSignal) {
  return requestJson<{ classes: Classroom[] }>('/api/teacher/classes', { signal, headers: auth(token) })
}

export function changeClass(token: string, action: 'create' | 'rename' | 'invite', id: string, name?: string) {
  const path = '/api/teacher/classes' + (action === 'create' ? '' : `/${encodeURIComponent(id)}/${action}`)
  return requestJson<ClassroomIdentity & { invite_code?: string }>(path, {
    method: 'POST', headers: { ...auth(token), 'Content-Type': 'application/json' },
    body: JSON.stringify({ request_id: crypto.randomUUID(), name }),
  })
}

function queryFor(id: string, filters: Filters) {
  const query = new URLSearchParams({ class_id: id })
  for (const [field, value] of Object.entries(filters)) if (value) query.set(field, value)
  return query.toString()
}

export function loadReport(token: string, id: string, filters: Filters, signal: AbortSignal) {
  return requestJson<Report>(`/api/teacher/summary?${queryFor(id, filters)}`, { signal, headers: auth(token) })
}

export async function downloadReport(token: string, id: string, filters: Filters) {
  const response = await requestApi(`/api/teacher/export?${queryFor(id, filters)}`, { headers: auth(token) })
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = 'thinkfirst-summary.csv'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
