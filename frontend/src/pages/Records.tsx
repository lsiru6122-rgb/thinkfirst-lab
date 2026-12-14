import { useEffect, useRef, useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiError, loadOlderHistory, statusText, useHistory, useProblems } from '../api'
import type { History } from '../api'
import { EmptyState, Loading } from '../components/States'
import { ScoreDetails } from '../components/TutorPanel'

type Page<T> = { rows: T[]; next?: string | null }

function useRecordPages<T>(first: Page<T>, load: (cursor: string, signal: AbortSignal) => Promise<Page<T>>) {
  const [pages, setPages] = useState([first])
  const [index, setIndex] = useState(0)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const request = useRef<AbortController | null>(null)
  const page = pages[index]

  useEffect(() => () => request.current?.abort(), [])

  function newer() {
    if (request.current) return
    setError('')
    setIndex((value) => Math.max(0, value - 1))
  }

  async function older() {
    if (request.current || !page.next) return
    setError('')
    if (index + 1 < pages.length) {
      setIndex((value) => Math.min(pages.length - 1, value + 1))
      return
    }
    const controller = new AbortController()
    request.current = controller
    setLoading(true)
    try {
      const next = await load(page.next, controller.signal)
      if (!controller.signal.aborted) {
        setPages((value) => [...value, next])
        setIndex(index + 1)
      }
    } catch (cause) {
      if (!controller.signal.aborted) setError(apiError(cause).message)
    } finally {
      request.current = null
      if (!controller.signal.aborted) setLoading(false)
    }
  }

  return { page, index, error, loading, newer, older }
}

function HistoryPager({ label, page, index, error, loading, newer, older }: {
  label: string; page: { next?: string | null }; index: number; error: string; loading: boolean
  newer: () => void; older: () => Promise<void>
}) {
  if (index === 0 && !page.next) return null
  return <>
    <nav className="history-pager" aria-label={label}>
      <button className="button button-secondary" type="button" onClick={newer} disabled={loading || index === 0}>較新紀錄</button>
      <span className="muted" role="status">{loading ? '正在載入較早紀錄…' : `第 ${index + 1} 頁`}</span>
      <button className="button button-secondary" type="button" onClick={() => void older()} disabled={loading || !page.next}>
        {error ? '重試載入較早紀錄' : '較早紀錄'}
      </button>
    </nav>
    {error && <p className="state-line state-error" role="alert">{error}</p>}
  </>
}

export function HistoryPage() {
  const [revision, setRevision] = useState(0)
  const history = useHistory(undefined, revision)
  const catalog = useProblems()
  const titles = new Map(catalog.status === 'ready' ? catalog.data.map((item) => [item.id, item.title]) : [])
  return (
    <div className="shell-width subpage">
      <div className="page-heading">
        <h1>學習歷程</h1>
        <p>回顧這個匿名身分的執行、提示、預測與提交結果。</p>
      </div>
      {history.status === 'loading' && <Loading>正在載入學習紀錄…</Loading>}
      {history.status === 'error' && <>
        <p className="state-line state-error" role="alert">{history.error.message}</p>
        <button className="button button-secondary" type="button" onClick={() => setRevision((value) => value + 1)}>
          重新載入學習紀錄
        </button>
      </>}
      {history.status === 'ready' && <HistoryResults data={history.data} titles={titles} />}
    </div>
  )
}

function HistoryResults({ data, titles }: { data: History; titles: Map<string, string> }) {
  const attempts = useRecordPages({ rows: data.events, next: data.next_run_cursor }, async (cursor, signal) => {
    const result = await loadOlderHistory('before_run', cursor, signal)
    return { rows: result.events, next: result.next_run_cursor }
  })
  const learning = useRecordPages({ rows: data.learning_events, next: data.next_learning_cursor }, async (cursor, signal) => {
    const result = await loadOlderHistory('before_learning', cursor, signal)
    return { rows: result.learning_events, next: result.next_learning_cursor }
  })
  if (data.events.length === 0 && data.learning_events.length === 0) {
    return <EmptyState title="暫無學習紀錄">
      <p>第一次執行或提交後，可在這裡查看結果。</p>
      <Link className="button button-primary" to="/problems">前往題庫 <ArrowRight size={16} aria-hidden="true" /></Link>
    </EmptyState>
  }
  return <>
    {data.events.length > 0 && <section aria-label="執行與提交紀錄" aria-busy={attempts.loading}>
      <div className="history-table">
        <table>
          <caption className="visually-hidden">執行與提交紀錄</caption>
          <thead><tr><th scope="col">題目</th><th scope="col">操作</th><th scope="col">結果</th>
            <th scope="col">測資通過</th><th scope="col">AST 結構</th><th scope="col">提示與有效修改</th>
            <th scope="col">思考指數</th><th scope="col">完成時間</th></tr></thead>
          <tbody>
            {attempts.page.rows.map((item) => (
              <tr key={item.run_id}>
                <td><Link className="text-link" to={`/practice/${item.problem_id}`}>{titles.get(item.problem_id) ?? item.problem_id}</Link></td>
                <td>{item.mode === 'submit' ? '提交' : '執行'}</td>
                <td>{statusText[item.status]}</td>
                <td>{item.total ? `${item.passed}／${item.total}` : '未執行'}</td>
                <td>{item.ast_changed === null ? '無 AST' : item.ast_changed ? '有變動' : '無變動'}</td>
                <td>{item.hint_stage ?? '—'}{item.modified && ` · ${item.effective ? '有效修改' : '修改待驗證'}`}</td>
                <td>{item.score_factors ? <details><summary>{item.score_factors.score} 分</summary><ScoreDetails factors={item.score_factors} /></details> : '—'}</td>
                <td><time dateTime={item.finished_at}>{new Date(item.finished_at).toLocaleString('zh-TW')}</time></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <HistoryPager label="執行與提交紀錄分頁" {...attempts} />
    </section>}
    {data.learning_events.length > 0 && <section className="tutor-history" aria-label="提示與預測紀錄" aria-busy={learning.loading}>
      <div className="history-table">
        <table>
          <caption>提示與預測紀錄</caption>
          <thead><tr><th scope="col">題目</th><th scope="col">階段</th><th scope="col">學習行為</th><th scope="col">時間</th></tr></thead>
          <tbody>{learning.page.rows.map((item) => <tr key={`${item.session_id}:${item.request_id}`}>
            <td>{titles.get(item.problem_id) ?? item.problem_id}</td>
            <td>{item.stage}</td>
            <td>{item.kind === 'hint' ? `查看提示（${item.source === 'rules' ? '規則備援' : 'AI'}）`
              : item.kind === 'advance' ? '解鎖階段'
                : `預測${item.correct ? '正確' : '未通過'}${item.first_attempt ? ' · 首答' : ''}`}</td>
            <td><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString('zh-TW')}</time></td>
          </tr>)}</tbody>
        </table>
      </div>
      <HistoryPager label="提示與預測紀錄分頁" {...learning} />
    </section>}
  </>
}
