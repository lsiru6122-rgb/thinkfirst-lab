import { Suspense, lazy, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { ArrowLeft, CodeXml, Info, Play, RotateCcw, Send } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { apiError, createPractice, evaluatePractice, inputExample, loadTutor, useEndpoint } from '../api'
import type { ProblemDetail, RunResult, TutorState } from '../api'
import { AstResults, ExecutionResults, TraceResults } from '../components/PracticeResults'
import type { EditorLocation } from '../components/PythonEditor'
import { ConnectionError, Loading } from '../components/States'
import { TabBar } from '../components/TabBar'
import { ScoreDetails, TutorPanel } from '../components/TutorPanel'
import { NotFoundPage } from './Problems'

const PythonEditor = lazy(() => import('../components/PythonEditor'))

const practiceTabs = [
  { id: 'problem', label: '題目' },
  { id: 'editor', label: '編輯器' },
  { id: 'tutor', label: '導師' },
]

const resultTabs = [
  { id: 'execution', label: '執行輸出' },
  { id: 'ast', label: 'AST 候選行' },
  { id: 'trace', label: '變數追蹤' },
]

export function PracticePage() {
  const { id } = useParams()
  const problem = useEndpoint<ProblemDetail>(`/api/problems/${encodeURIComponent(id ?? '')}`)
  if (problem.status === 'loading') {
    return <div className="shell-width subpage"><Loading>正在載入練習室…</Loading></div>
  }
  if (problem.status === 'error') {
    if (problem.error.status === 404) return <NotFoundPage problem />
    return <div className="shell-width subpage"><ConnectionError /></div>
  }
  return <Workspace key={problem.data.id} problem={problem.data} />
}

function Workspace({ problem }: { problem: ProblemDetail }) {
  const sessionKey = `thinkfirst.practice.${problem.id}`
  const [code, setCode] = useState(problem.starter_code)
  const [activePane, setActivePane] = useState('problem')
  const [activeResult, setActiveResult] = useState('execution')
  const [result, setResult] = useState<RunResult | null>(null)
  const [resultCode, setResultCode] = useState('')
  const [traced, setTraced] = useState(problem.trace_case_id)
  const [traceCursor, setTraceCursor] = useState(0)
  const [location, setLocation] = useState<EditorLocation>()
  const [busy, setBusy] = useState<'run' | 'submit' | null>(null)
  const [error, setError] = useState('')
  const [sessionId, setSessionId] = useState(() => window.sessionStorage.getItem(sessionKey) ?? undefined)
  const [tutor, setTutor] = useState<TutorState | null>(null)
  const inflight = useRef<AbortController>()
  const changed = code !== problem.starter_code
  const attached = code === resultCode && result !== null
  const completed = Boolean(result?.completed || tutor?.completed)
  const factors = result?.score_factors ?? tutor?.score_factors

  useEffect(() => () => inflight.current?.abort(), [])
  useEffect(() => {
    if (!sessionId) return
    const controller = new AbortController()
    void loadTutor(sessionId, controller.signal).then((data) => {
      if (!controller.signal.aborted) setTutor((current) => current && current.version > data.version ? current : data)
    }).catch((cause) => {
      if (controller.signal.aborted) return
      const failure = apiError(cause)
      if (['UNAUTHENTICATED', 'FORBIDDEN', 'SESSION_NOT_FOUND'].includes(failure.code)) {
        window.sessionStorage.removeItem(sessionKey)
        setSessionId(undefined)
        setTutor(null)
      } else {
        setError(failure.message)
      }
    })
    return () => controller.abort()
  }, [sessionId, sessionKey])

  async function execute(mode: 'run' | 'submit') {
    if (inflight.current || completed) return
    const controller = new AbortController()
    inflight.current = controller
    setBusy(mode)
    setError('')
    setActiveResult('execution')
    setLocation(undefined)
    setResult(null)
    try {
      const activeSession = sessionId ?? (await createPractice(problem.id, controller.signal)).session_id
      if (controller.signal.aborted) return
      if (!sessionId) {
        window.sessionStorage.setItem(sessionKey, activeSession)
        setSessionId(activeSession)
      }
      const payload = await evaluatePractice(activeSession, mode, code, traced, controller.signal)
      if (!controller.signal.aborted) {
        setResult(payload)
        setResultCode(code)
        setTraceCursor(0)
      }
    } catch (cause) {
      if (!controller.signal.aborted) {
        const failure = apiError(cause)
        if (['UNAUTHENTICATED', 'FORBIDDEN', 'SESSION_NOT_FOUND', 'PROBLEM_UPDATED'].includes(failure.code)) {
          window.sessionStorage.removeItem(sessionKey)
          setSessionId(undefined)
          setTutor(null)
        } else if (failure.code === 'SESSION_COMPLETED' && sessionId) {
          const status = await loadTutor(sessionId, controller.signal).catch(() => null)
          if (status && !controller.signal.aborted) setTutor(status)
        }
        setError(failure.message)
      }
    } finally {
      inflight.current = undefined
      if (!controller.signal.aborted) setBusy(null)
    }
  }

  function resetCode() {
    if (window.confirm('要將編輯器還原到初始內容嗎？學習歷程會保留。')) {
      setCode(problem.starter_code)
      setLocation(undefined)
    }
  }

  function startOver() {
    if (!window.confirm('要另開練習並載入初始內容嗎？學習歷程會保留。')) return
    window.sessionStorage.removeItem(sessionKey)
    setSessionId(undefined)
    setTutor(null)
    setCode(problem.starter_code)
    setResult(null)
    setError('')
    setLocation(undefined)
  }

  function focusLine(line: number, column = 1) {
    setActivePane('editor')
    setLocation({ line, column })
  }

  const focus = attached ? focusLine : undefined
  const markers = attached ? result.diagnostics : []
  const syntax = attached ? result.syntax_error : null
  const traceLine = attached && activeResult === 'trace' ? result.trace?.steps[traceCursor]?.line : undefined

  return (
    <div className="shell-width subpage practice">
      <Link className="back-link" to="/problems"><ArrowLeft size={16} aria-hidden="true" /> 返回題庫</Link>
      <div className="page-heading practice-heading">
        <div><h1>{problem.title}</h1><p>Python 除錯練習室</p></div>
      </div>
      <div className="notice">
        <Info size={18} aria-hidden="true" />
        <span>執行會檢查公開測資。提交會加入隱藏測資，並將正式結果記到學習歷程。</span>
      </div>

      <TabBar id="practice" label="練習室面板" tabs={practiceTabs} active={activePane} onChange={setActivePane} className="practice-tabs" />
      <div className="practice-grid">
        <PracticePane id="problem" active={activePane}>
          <div className="panel-title"><h2>題目說明</h2><span className="difficulty">{problem.difficulty}</span></div>
          <div className="problem-detail">
            <p>{problem.statement}</p>
            <h3>輸入與輸出</h3>
            <p>{problem.input_spec}</p>
            <p>{problem.output_spec}</p>
            <h3>公開測資</h3>
            {problem.public_cases.map((test) => (
              <details className="sample-details" key={test.id} open={test.id === problem.trace_case_id}>
                <summary>{test.label}</summary>
                <dl className="sample-case">
                  <div><dt>輸入</dt><dd><code>{inputExample(problem, test)}</code></dd></div>
                  <div><dt>預期回傳</dt><dd><code>{JSON.stringify(test.expected)}</code></dd></div>
                </dl>
              </details>
            ))}
          </div>
        </PracticePane>

        <PracticePane id="editor" active={activePane} className="editor-panel">
          <div className="panel-title">
            <h2><CodeXml size={18} aria-hidden="true" /> 程式碼編輯器</h2>
            <span className="editor-language">Python</span>
          </div>
          <Suspense fallback={<div className="editor-loading">正在載入編輯器…</div>}>
            <PythonEditor
              value={code} onChange={setCode} readonly={busy !== null} diagnostics={markers}
              syntax={syntax} location={attached ? location : undefined} traceLine={traceLine}
            />
          </Suspense>
          <div className="editor-actions">
            <button className="button button-primary" type="button" disabled={busy !== null || !code.trim() || completed} onClick={() => void execute('run')}>
              <Play size={15} aria-hidden="true" /> 執行
            </button>
            <button className="button button-secondary" type="button" disabled={busy !== null || !code.trim() || completed} onClick={() => void execute('submit')}>
              <Send size={15} aria-hidden="true" /> 提交
            </button>
            {sessionId && <button className="button button-secondary" type="button" disabled={busy !== null} onClick={startOver}>另開練習</button>}
            <button className="button button-secondary reset-button" type="button" disabled={!changed || busy !== null} onClick={resetCode}>
              <RotateCcw size={15} aria-hidden="true" /> 重設
            </button>
          </div>
        </PracticePane>

        <PracticePane id="tutor" active={activePane}>
          <TutorPanel key={sessionId ?? 'new'} problem={problem} sessionId={sessionId}
            runId={result?.run_id ?? tutor?.run_id ?? null} state={tutor} completed={completed} busy={busy !== null}
            onUpdate={setTutor} />
        </PracticePane>
      </div>

      <section className="results-panel" aria-label="除錯結果">
        <TabBar id="result" label="除錯結果" tabs={resultTabs} active={activeResult} onChange={setActiveResult} />
        {busy && <p className="result-feedback" role="status">正在隔離環境{busy === 'submit' ? '驗證提交' : '執行公開測資'}…</p>}
        {error && <p className="result-feedback" role="alert">{error}</p>}
        {factors && <ScoreDetails factors={factors} />}
        {result && !attached && <p className="result-feedback muted">下方結果對應上一次執行的版本。重新執行可更新候選行與追蹤。</p>}
        {resultTabs.map(({ id }) => (
          <div className="result-content" key={id} id={`result-panel-${id}`} role="tabpanel"
            hidden={activeResult !== id} aria-labelledby={`result-tab-${id}`} tabIndex={0}>
            {id === 'execution' && <ExecutionResults result={result} problem={problem} focusLine={focus} />}
            {id === 'ast' && <AstResults result={result} problem={problem} focusLine={focus} />}
            {id === 'trace' && (
              <TraceResults result={result} problem={problem} selection={traced} changeSelection={setTraced}
                cursor={traceCursor} moveCursor={setTraceCursor} busy={busy !== null} focusLine={focus} />
            )}
          </div>
        ))}
      </section>
    </div>
  )
}

function PracticePane({
  id, active, children, className = '',
}: {
  id: string
  active: string
  children: ReactNode
  className?: string
}) {
  return (
    <section
      className={`practice-panel ${className}`}
      data-active={id === active}
      role="tabpanel"
      id={`practice-panel-${id}`}
      aria-labelledby={`practice-tab-${id}`}
    >
      {children}
    </section>
  )
}
