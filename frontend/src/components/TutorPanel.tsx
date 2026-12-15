import { useEffect, useRef, useState } from 'react'
import { Lightbulb } from 'lucide-react'
import { apiError, loadTutor, updateTutor } from '../api'
import type { ProblemDetail, ScoreFactors, TutorState } from '../api'

const titles = { L1: '概念定位反問', L2: '動態反例', L3: '自然語言邏輯拆解' } as const
type Action = 'hint' | 'verify' | 'advance'

export function ScoreDetails({ factors }: { factors: ScoreFactors }) {
  const value = (factor: number) => new Intl.NumberFormat('zh-TW', { maximumFractionDigits: 3 }).format(factor)
  return (
    <div className="score-details">
      <strong>Think-First 思考指數 {factors.score} 分</strong>
      <p>提示權重 {value(factors.w)} · 有效修改 {factors.effective}／{factors.modified}（{value(factors.c_iter)}）</p>
      <p>首答正確 {factors.first_correct}／{factors.answered}（{value(factors.r_verify)}）</p>
      <p className="muted">用於回顧學習過程，正式成績另行評量。</p>
    </div>
  )
}

export function TutorPanel({ problem, sessionId, runId, state, completed, busy, onUpdate }: {
  problem: ProblemDetail; sessionId: string | undefined; runId: string | null; state: TutorState | null
  completed: boolean; busy: boolean; onUpdate: (next: TutorState) => void
}) {
  const [answer, setAnswer] = useState('')
  const [working, setWorking] = useState<Action | null>(null)
  const [now, setNow] = useState(() => Date.now())
  const [error, setError] = useState('')
  const inflight = useRef<AbortController>()
  const stage = state?.stage ?? 'L1'
  const hint = state?.hint
  const seconds = Math.max(0, Math.ceil(((state?.cooldown_until ?? 0) - now) / 1000))
  const canAct = Boolean(sessionId && !busy && !working && !completed)

  useEffect(() => () => inflight.current?.abort(), [])
  useEffect(() => {
    if (!seconds) return
    const timer = window.setInterval(() => setNow(Date.now()), 250)
    return () => window.clearInterval(timer)
  }, [seconds])

  async function act(action: Action, fields: Record<string, string | number>) {
    if (!canAct || !sessionId || inflight.current) return
    const controller = new AbortController()
    inflight.current = controller
    setWorking(action)
    setError('')
    try {
      const updated = await updateTutor(sessionId, action, fields, controller.signal)
      if (controller.signal.aborted) return
      setNow(Date.now())
      setAnswer('')
      onUpdate(updated)
    } catch (cause) {
      if (controller.signal.aborted) return
      const failure = apiError(cause)
      setError(failure.message)
      if ([409, 429].includes(failure.status)) {
        const latest = await loadTutor(sessionId, controller.signal).catch(() => null)
        if (latest && !controller.signal.aborted) {
          setNow(Date.now())
          onUpdate(latest)
        }
      }
    } finally {
      inflight.current = undefined
      if (!controller.signal.aborted) setWorking(null)
    }
  }

  return (
    <>
      <div className="panel-title"><h2><Lightbulb size={18} aria-hidden="true" /> 除錯導師</h2></div>
      <div className="tutor-body">
        <ol className="stages" aria-label="提示階段">
          {Object.entries(titles).map(([level, title]) => (
            <li key={level} aria-current={stage === level ? 'step' : undefined}><span>{level}</span> {title}</li>
          ))}
        </ol>
        {!runId && !completed && <p className="tutor-note">先執行程式，再從實際結果索取提示。</p>}
        {!hint && !completed && (
          <button className="button button-secondary hint-button" type="button" disabled={!canAct || !runId}
            onClick={() => { if (runId) void act('hint', { run_id: runId }) }}>索取提示</button>
        )}
        {hint && <div className="hint-content">
          <p className="tutor-note">{hint.source === 'ai' ? 'AI 即時提示 · 已通過防洩題檢查' : '規則備援'}</p>
          {hint.line && <p className="tutor-note">提示所用的執行版本 · 候選第 {hint.line} 行</p>}
          <h3>{hint.question}</h3>
          {stage === 'L3' ? <ol>{hint.explanation.split('\n').map((step) => <li key={step}>{step}</li>)}</ol>
            : <p className="hint-explanation">{hint.explanation}</p>}
          {hint.input_kind === 'sandbox_counterexample' && <p className="tutor-note">沙盒驗證的動態反例</p>}
          {stage === 'L2' && hint.input_kind !== 'sandbox_counterexample' && <p className="tutor-note">以公開測資推演</p>}
        </div>}
        <form onSubmit={(event) => {
          event.preventDefault()
          if (state?.prediction_id && answer.trim()) void act('verify', { prediction_id: state.prediction_id, answer })
        }}>
          <fieldset className="prediction">
            <legend>輸出預測</legend>
            {hint && <>
              <p>{hint.prediction_prompt}</p>
              <code>{problem.parameters.map((name, index) => `${name}=${JSON.stringify(hint.input[index])}`).join(', ')}</code>
            </>}
            <label className="visually-hidden" htmlFor="prediction-answer">預測答案</label>
            <input id="prediction-answer" value={answer} onChange={(event) => setAnswer(event.target.value)}
              disabled={!canAct || !hint || state?.verified || seconds > 0} maxLength={2048} autoComplete="off"
              placeholder={hint ? '整數或整數列表' : '請先取得提示'} />
            <div className="prediction-actions">
              <button className="button button-secondary" type="submit" disabled={!canAct || !hint || !answer.trim() || state?.verified || seconds > 0}>驗證預測</button>
              <button className="button button-secondary" type="button" disabled={!canAct || !state?.can_advance}
                onClick={() => { if (state) void act('advance', { version: state.version }) }}>下一階</button>
            </div>
          </fieldset>
        </form>
        {working && <p className="tutor-note" role="status">正在處理提示進度…</p>}
        {seconds > 0 && !completed && <p className="tutor-note" role="status">預測未通過，{seconds} 秒後可再試。</p>}
        {state?.verified && !completed && <p className="tutor-note" role="status">{stage === 'L3' ? '預測正確，三階引導已完成。' : '預測正確，可前往下一階。'}</p>}
        {completed && <p className="tutor-note">練習已完成，提示及計分已鎖定。</p>}
        {error && <p className="tutor-note" role="alert">{error}</p>}
      </div>
    </>
  )
}
