import { useEffect, useState } from 'react'

const baseUrl = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const studentKey = 'thinkfirst.student-token'
let issuing: Promise<string> | undefined

export type Problem = {
  id: string
  title: string
  category: string
  description: string
  difficulty: '入門' | '基礎' | '進階'
}

export type Value = number | string | boolean | null | Value[]

export type PublicCase = {
  id: string
  label: string
  args: Value[]
  expected: Value
}

export type ProblemDetail = Problem & {
  version: number
  statement: string
  input_spec: string
  output_spec: string
  function_name: string
  parameters: string[]
  knowledge_points: string[]
  error_category: string
  starter_code: string
  public_cases: PublicCase[]
  trace_case_id: string
}

export const statusText = {
  passed: '通過',
  failed: '測資未通過',
  syntax_error: '語法錯誤',
  restricted: '超出練習允許的操作',
  runtime_error: '執行錯誤',
  timeout: '執行逾時',
  memory_limit: '超過記憶體限制',
  output_limit: '輸出達到上限',
} as const

export type RunStatus = keyof typeof statusText
export type Diagnostic = {
  rule_id: string
  line: number
  column: number
  reason: string
  evidence: { case_id: string; status: RunStatus }[]
}
export type SyntaxIssue = { line: number | null; column: number | null; message: string }

export type CaseResult = {
  case: PublicCase
  case_id: string
  status: RunStatus
  actual: Value
  stdout: string
  elapsed_ms: number | null
  error: { type: string; line: number | null } | null
}

export type TraceStep = {
  line: number
  event: 'line' | 'call' | 'return' | 'condition' | 'loop'
  function: string
  depth: number
  variables: Record<string, Value>
  condition: boolean | null
}

export type RunResult = {
  run_id: string
  mode: 'run' | 'submit'
  status: RunStatus
  completed: boolean
  ast_changed: boolean | null
  passed: number
  total: number
  elapsed_ms: number | null
  public_results: CaseResult[]
  diagnostics: Diagnostic[]
  syntax_error: SyntaxIssue | null
  trace: { case_id: string; steps: TraceStep[]; truncated: boolean } | null
  score: number | null
  score_factors: ScoreFactors | null
}

export type Stage = 'L1' | 'L2' | 'L3'
export type ScoreFactors = {
  score: number; w: number; c_iter: number; r_verify: number
  modified: number; effective: number; answered: number; first_correct: number
}
export type TutorState = {
  stage: Stage; version: number; prediction_id: string | null; run_id: string | null
  verified: boolean; can_advance: boolean; cooldown_until: number | null; completed: boolean
  score_factors: ScoreFactors | null; correct?: boolean
  hint: {
    question: string; explanation: string; prediction_prompt: string; input: Value[]
    line: number | null
    source: 'ai' | 'rules'; input_kind: 'public_case' | 'public_spec' | 'sandbox_counterexample'
  } | null
}

type HistoryEntry = Pick<RunResult, 'run_id' | 'mode' | 'status' | 'passed' | 'total' | 'ast_changed'> & {
  problem_id: string
  finished_at: string
  completed_at: string | null
  hint_stage?: Stage | null
  modified?: boolean
  effective?: boolean
  score_factors?: ScoreFactors | null
}

type LearningEvent = {
  session_id: string; request_id: string; problem_id: string; stage: Stage; created_at: string
} & ({ kind: 'hint'; source: 'rules' | 'ai' } | { kind: 'verify'; correct: boolean; first_attempt: boolean } | { kind: 'advance' })

export type History = {
  events: HistoryEntry[]; completed_problems: string[]; learning_events: LearningEvent[]
  next_run_cursor?: string | null; next_learning_cursor?: string | null
}

const historyPageSize = 30

type Remote<T> = { status: 'loading' } | { status: 'error'; error: ApiError } | { status: 'ready'; data: T }

export class ApiError extends Error {
  constructor(message: string, public status: number, public code: string) {
    super(message)
    this.name = 'ApiError'
  }
}

export function apiError(error: unknown) {
  return error instanceof ApiError ? error : new ApiError('無法連線至 API，請確認後端服務再重試。', 0, 'CONNECTION_FAILED')
}

export async function requestApi(path: string, options: RequestInit = {}) {
  const response = await fetch(baseUrl + path, { cache: 'no-store', ...options })
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    if (typeof payload?.message === 'string' && typeof payload?.code === 'string') {
      throw new ApiError(payload.message, response.status, payload.code)
    }
    throw new ApiError('API 暫時無法使用，請確認後端服務再重試。', response.status, 'CONNECTION_FAILED')
  }
  return response
}

export async function requestJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  return await (await requestApi(path, options)).json() as T
}

function storedToken() {
  const persistent = window.localStorage.getItem(studentKey)
  const legacy = window.sessionStorage.getItem(studentKey)
  if (!legacy) return persistent

  // A Stage 2 tab can still own a different history from the saved browser identity.
  if (persistent && persistent !== legacy) return legacy
  if (!persistent) window.localStorage.setItem(studentKey, legacy)
  window.sessionStorage.removeItem(studentKey)
  return legacy
}

async function tokenForStudent() {
  const stored = storedToken()
  if (stored) return stored
  issuing ??= requestJson<{ token: string }>('/api/auth/anonymous', { method: 'POST' })
    .then(({ token }) => {
      const existing = storedToken()
      if (existing) return existing
      window.localStorage.setItem(studentKey, token)
      return token
    })
    .finally(() => { issuing = undefined })
  return issuing
}

async function studentRequest<T>(path: string, options: RequestInit = {}, token?: string) {
  const credential = token ?? await tokenForStudent()
  const headers = new Headers(options.headers)
  headers.set('Authorization', `Bearer ${credential}`)
  try {
    return await requestJson<T>(path, { ...options, headers })
  } catch (error) {
    // A history request can reach an API temporarily attached to a different volume.
    if (token === undefined && error instanceof ApiError && error.status === 401) {
      for (const storage of [window.localStorage, window.sessionStorage]) {
        if (storage.getItem(studentKey) === credential) storage.removeItem(studentKey)
      }
    }
    throw error
  }
}

export function createPractice(problemId: string, signal: AbortSignal) {
  return studentRequest<{ session_id: string }>('/api/sessions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ problem_id: problemId, request_id: crypto.randomUUID() }),
    signal,
  })
}

export type ClassroomIdentity = { id: string; name: string }

export function loadClassroom(signal: AbortSignal) {
  const token = storedToken()
  return token ? studentRequest<ClassroomIdentity>('/api/classes/current', { signal }, token) : Promise.resolve(null)
}

export function joinClassroom(inviteCode: string | null) {
  return studentRequest<ClassroomIdentity>('/api/classes/join', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ invite_code: inviteCode, request_id: crypto.randomUUID() }),
  }, storedToken() ?? undefined)
}

export function evaluatePractice(sessionId: string, mode: 'run' | 'submit', code: string, traced: string, signal: AbortSignal) {
  return studentRequest<RunResult>(`/api/sessions/${sessionId}/${mode}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code, trace_case_id: traced, request_id: crypto.randomUUID() }),
    signal,
  })
}

export function loadTutor(sessionId: string, signal: AbortSignal) {
  return studentRequest<TutorState>(`/api/sessions/${sessionId}/tutor`, { signal }, storedToken() ?? undefined)
}

export function updateTutor(sessionId: string, action: 'hint' | 'verify' | 'advance', fields: Record<string, string | number>, signal: AbortSignal) {
  return studentRequest<TutorState>(`/api/sessions/${sessionId}/${action}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...fields, request_id: crypto.randomUUID() }), signal,
  })
}

function useRemote<T>(path: string, load: (path: string, signal: AbortSignal) => Promise<T>, revision = 0) {
  const [entry, setEntry] = useState<{ path: string; revision: number; result: Remote<T> }>(
    { path, revision, result: { status: 'loading' } },
  )

  useEffect(() => {
    const controller = new AbortController()
    void load(path, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setEntry({ path, revision, result: { status: 'ready', data } })
      })
      .catch((error) => {
        if (!controller.signal.aborted) setEntry({ path, revision, result: { status: 'error', error: apiError(error) } })
      })
    return () => controller.abort()
  }, [path, load, revision])

  return entry.path === path && entry.revision === revision ? entry.result : { status: 'loading' } as const
}

function loadEndpoint<T>(path: string, signal: AbortSignal) {
  return requestJson<T>(path, { signal })
}

async function loadHistory(path: string, signal: AbortSignal): Promise<History> {
  const stored = storedToken()
  if (!stored) return { events: [], completed_problems: [], learning_events: [] }
  return studentRequest<History>(path, { signal }, stored)
}

export function useEndpoint<T>(path: string) {
  return useRemote(path, loadEndpoint<T>)
}

export function useProblems() {
  return useEndpoint<Problem[]>('/api/problems')
}

export function useHistory(limit = historyPageSize, revision = 0) {
  return useRemote('/api/history?limit=' + limit, loadHistory, revision)
}

export function loadOlderHistory(field: 'before_run' | 'before_learning', cursor: string, signal: AbortSignal) {
  const query = new URLSearchParams({ limit: String(historyPageSize), [field]: cursor })
  return loadHistory('/api/history?' + query, signal)
}

export function inputExample(problem: ProblemDetail, test: PublicCase) {
  return problem.parameters.map((name, index) => `${name}=${JSON.stringify(test.args[index])}`).join(', ')
}
