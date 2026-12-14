import { useCallback, useEffect, useState } from 'react'
import { Download, LogOut, Users } from 'lucide-react'
import { apiError, useProblems } from '../api'
import { EmptyState, Loading } from '../components/States'
import { changeClass, downloadReport, loadClasses, loadReport, loginTeacher } from '../teacherApi'
import type { Classroom, Filters, Report } from '../teacherApi'

const teacherKey = 'thinkfirst.teacher-token'
const percent = new Intl.NumberFormat('zh-TW', { style: 'percent', maximumFractionDigits: 1 })
const emptyFilters: Filters = { problem_id: '', date_from: '', date_to: '' }

function message(cause: unknown, expire: () => void) {
  const failure = apiError(cause)
  if (failure.status === 401) expire()
  return failure.message
}

export function TeacherPage() {
  const [token, setToken] = useState(() => window.sessionStorage.getItem(teacherKey))
  const logout = useCallback(() => {
    window.sessionStorage.removeItem(teacherKey)
    setToken(null)
  }, [])
  return <div className="shell-width subpage">
    <div className="page-heading teacher-heading">
      <div><h1>教師診斷</h1><p>依班級回顧練習完成情況、提示使用與常見錯誤。</p></div>
      {token && <button className="button button-secondary" type="button" onClick={logout}><LogOut size={16} aria-hidden="true" /> 登出</button>}
    </div>
    {token ? <TeacherDashboard token={token} expire={logout} /> : <TeacherLogin onLogin={(value) => {
      window.sessionStorage.setItem(teacherKey, value)
      setToken(value)
    }} />}
  </div>
}

function TeacherLogin({ onLogin }: { onLogin: (token: string) => void }) {
  const [key, setKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit() {
    setBusy(true)
    setError('')
    try {
      const { token } = await loginTeacher(key)
      setKey('')
      onLogin(token)
    } catch (cause) {
      setError(apiError(cause).message)
    } finally {
      setBusy(false)
    }
  }
  return <section className="class-panel teacher-login">
    <h2>教師登入</h2>
    <form className="class-form" onSubmit={(event) => { event.preventDefault(); void submit() }}>
      <label>教師金鑰<input type="password" autoComplete="current-password" required maxLength={128} value={key} onChange={(event) => setKey(event.target.value)} /></label>
      <button className="button button-primary" type="submit" disabled={busy || !key}>{busy ? '登入中…' : '登入'}</button>
    </form>
    {error && <p className="state-line state-error" role="alert">{error}</p>}
  </section>
}

function TeacherDashboard({ token, expire }: { token: string; expire: () => void }) {
  const [classes, setClasses] = useState<Classroom[] | null>(null)
  const [id, setId] = useState('')
  const [invite, setInvite] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const active = classes?.find((item) => item.id === id) ?? classes?.[0]

  useEffect(() => {
    const controller = new AbortController()
    void loadClasses(token, controller.signal).then((value) => {
      if (!controller.signal.aborted) setClasses(value.classes)
    }).catch((cause) => {
      if (!controller.signal.aborted) setError(message(cause, expire))
    })
    return () => controller.abort()
  }, [token, expire])

  async function save(action: 'create' | 'rename' | 'invite', name?: string) {
    if (action !== 'create' && !active) return
    setBusy(true)
    setError('')
    setInvite('')
    setNotice('')
    try {
      const updated = await changeClass(token, action, active?.id ?? '', name)
      setId(updated.id)
      setInvite(updated.invite_code ?? '')
      setNotice(action === 'create' ? '班級已建立。' : action === 'rename' ? '班級名稱已更新。' : '已換發加入碼。')
      setClasses((await loadClasses(token)).classes)
    } catch (cause) {
      setError(message(cause, expire))
    } finally {
      setBusy(false)
    }
  }

  return <>
    {error && <p className="state-line state-error" role="alert">{error}</p>}
    {classes === null && !error && <Loading>正在載入班級…</Loading>}
    {classes && <section className="class-panel">
      <div className="class-form">
        <label>班級<select value={active?.id ?? ''} disabled={busy} onChange={(event) => {
          setId(event.target.value); setInvite(''); setNotice('')
        }}>
          {classes.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
        </select></label>
        {active && <p className="class-members"><Users size={16} aria-hidden="true" /> 目前班級人數 {active.members}</p>}
      </div>
      <details className="class-manage">
        <summary>管理班級</summary>
        <form className="class-form" onSubmit={(event) => {
          event.preventDefault(); void save('create', String(new FormData(event.currentTarget).get('name') ?? ''))
        }}>
          <label>新班級名稱<input name="name" required maxLength={60} /></label>
          <button className="button button-primary" type="submit" disabled={busy}>建立班級</button>
        </form>
        {active && <form key={`${active.id}:${active.name}`} className="class-form" onSubmit={(event) => {
          event.preventDefault(); void save('rename', String(new FormData(event.currentTarget).get('name') ?? ''))
        }}>
          <label>班級名稱<input name="name" defaultValue={active.name} required maxLength={60} /></label>
          <button className="button button-secondary" type="submit" disabled={busy}>儲存名稱</button>
          <button className="button button-secondary" type="button" disabled={busy} onClick={() => void save('invite')}>{active.has_invite ? '換發加入碼' : '產生加入碼'}</button>
        </form>}
        {notice && <p role="status">{notice}</p>}
        {invite && <p>加入碼 <output className="class-invite" aria-label="班級加入碼">{invite}</output></p>}
      </details>
    </section>}
    {active && <ReportPanel key={active.id} classroom={active} token={token} expire={expire} />}
  </>
}

function ReportPanel({ classroom, token, expire }: { classroom: Classroom; token: string; expire: () => void }) {
  const problems = useProblems()
  const [filters, setFilters] = useState<Filters>(emptyFilters)
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState<{ revision: number; report?: Report; error?: string }>()
  const [exportError, setExportError] = useState('')
  const [exporting, setExporting] = useState(false)
  const current = result?.revision === revision ? result : undefined

  useEffect(() => {
    const controller = new AbortController()
    void loadReport(token, classroom.id, filters, controller.signal).then((report) => {
      if (!controller.signal.aborted) setResult({ revision, report })
    }).catch((cause) => {
      if (!controller.signal.aborted) setResult({ revision, error: message(cause, expire) })
    })
    return () => controller.abort()
  }, [classroom.id, token, filters, revision, expire])

  async function download() {
    setExporting(true)
    setExportError('')
    try {
      await downloadReport(token, classroom.id, filters)
    } catch (cause) {
      setExportError(message(cause, expire))
    } finally {
      setExporting(false)
    }
  }

  return <section className="class-panel class-report" aria-label="班級學習統計">
    <div className="teacher-heading">
      <h2>學習成效</h2>
      <button className="button button-secondary" type="button" disabled={!current?.report || exporting} onClick={() => void download()}>
        <Download size={16} aria-hidden="true" /> {exporting ? '正在匯出…' : '匯出 CSV'}
      </button>
    </div>
    <form className="class-form" onSubmit={(event) => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      setFilters({ problem_id: String(data.get('problem') ?? ''), date_from: String(data.get('from') ?? ''), date_to: String(data.get('to') ?? '') })
      setRevision((value) => value + 1)
    }}>
      <label>題目<select name="problem"><option value="">全部題目</option>
        {problems.status === 'ready' && problems.data.map((item) => <option value={item.id} key={item.id}>{item.title}</option>)}
      </select></label>
      <label>起始日期<input name="from" type="date" /></label>
      <label>結束日期<input name="to" type="date" /></label>
      <button className="button button-secondary" type="submit">套用篩選</button>
    </form>
    <p className="muted">日期依練習開始時間，使用 UTC+8。</p>
    {current?.error && <p className="state-line state-error" role="alert">{current.error}</p>}
    {exportError && <p className="state-line state-error" role="alert">{exportError}</p>}
    {!current && <Loading>正在彙整班級資料…</Loading>}
    {current?.report && <ReportResults report={current.report} />}
  </section>
}

function ReportResults({ report }: { report: Report }) {
  if (report.status === 'empty') return <EmptyState title="暫無班級資料"><p>這個篩選範圍尚無練習。</p></EmptyState>
  const { counts, outcomes } = report
  const visibleRate = (value: number | null) => value === null ? '無資料' : percent.format(value)
  const predictions = outcomes?.predictions
  return <div className="class-results">
    <dl className="class-metrics">
      <div><dt>有練習的匿名人數</dt><dd>{counts.learners}</dd></div>
      <div><dt>已開始練習</dt><dd>{counts.sessions}</dd></div>
      {outcomes && <>
        <div><dt>完成率</dt><dd>{visibleRate(outcomes.completion_rate)}<small>{outcomes.completed}／{counts.sessions} 次練習</small></dd></div>
        <div><dt>無提示修復率</dt><dd>{visibleRate(outcomes.unassisted_rate)}<small>{outcomes.unassisted}／{outcomes.completed} 次完成</small></dd></div>
        <div><dt>有效修改次數</dt><dd>{outcomes.effective_changes}</dd></div>
        <div><dt>思考指數平均</dt><dd>{outcomes.scores.mean ?? '無足量資料'}<small>{outcomes.scores.sessions} 次已計分</small></dd></div>
        {predictions && <div>
          <dt>預測首答正確率</dt>
          <dd>
            {predictions.answered === 0 ? '尚未作答' : predictions.rate === null ? '樣本不足' : percent.format(predictions.rate)}
            {predictions.answered > 0 && <small>{predictions.correct ?? '—'}／{predictions.answered} 題</small>}
          </dd>
        </div>}
      </>}
    </dl>
    {!outcomes && <p className="state-line">至少 {report.minimum_learners} 位匿名學生有練習時顯示成效明細。</p>}
    {outcomes && <div className="class-breakdowns">
      <section>
        <h3>每次練習使用的最高提示階</h3>
        <ul className="class-bars">{outcomes.hints.map(({ level, sessions }) => <li key={level}>
          <span>{level}</span><meter aria-label={level} min={0} max={counts.sessions} value={sessions} /><span>{sessions}／{counts.sessions}</span>
        </li>)}</ul>
      </section>
      <section>
        <h3>首次已確認錯誤</h3>
        {outcomes.errors.length === 0 && <p className="muted">沒有已確認的錯誤。</p>}
        {outcomes.errors.map((item) => <details className="class-error" key={item.id}>
          <summary>{item.label} · {item.sessions}／{outcomes.error_denominator} · {visibleRate(item.rate)}</summary>
          {item.problems.length > 0 ? <ul>{item.problems.map((problem) => <li key={problem.id}>{problem.title} · {problem.sessions} 次</li>)}</ul>
            : <p className="muted">此類的題目明細樣本不足。</p>}
        </details>)}
      </section>
    </div>}
  </div>
}
