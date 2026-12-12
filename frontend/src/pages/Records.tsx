import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { statusText, useHistory, useProblems } from '../api'
import { EmptyState, Loading } from '../components/States'
import { ScoreDetails } from '../components/TutorPanel'

export function HistoryPage() {
  const history = useHistory()
  const catalog = useProblems()
  const titles = new Map(catalog.status === 'ready' ? catalog.data.map((item) => [item.id, item.title]) : [])
  return (
    <div className="shell-width subpage">
      <div className="page-heading">
        <h1>學習歷程</h1>
        <p>回顧這個匿名身分的執行、提示、預測與提交結果。</p>
      </div>
      {history.status === 'loading' && <Loading>正在載入學習紀錄…</Loading>}
      {history.status === 'error' && <p className="state-line state-error" role="alert">{history.error.message}</p>}
      {history.status === 'ready' && history.data.events.length === 0 && (
        <EmptyState title="暫無學習紀錄">
          <p>第一次執行或提交後，可在這裡查看結果。</p>
          <Link className="button button-primary" to="/problems">前往題庫 <ArrowRight size={16} aria-hidden="true" /></Link>
        </EmptyState>
      )}
      {history.status === 'ready' && history.data.events.length > 0 && (
        <div className="history-table">
          <table>
            <caption className="visually-hidden">最近的執行或提交</caption>
            <thead><tr><th scope="col">題目</th><th scope="col">操作</th><th scope="col">結果</th>
              <th scope="col">測資通過</th><th scope="col">AST 結構</th><th scope="col">提示與有效修改</th>
              <th scope="col">思考指數</th><th scope="col">完成時間</th></tr></thead>
            <tbody>
              {history.data.events.map((item) => (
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
      )}
      {history.status === 'ready' && history.data.learning_events?.length > 0 && <section className="history-table tutor-history" aria-label="提示與預測紀錄">
        <table>
          <caption>提示與預測紀錄</caption>
          <thead><tr><th scope="col">題目</th><th scope="col">階段</th><th scope="col">學習行為</th><th scope="col">時間</th></tr></thead>
          <tbody>{history.data.learning_events.map((item) => <tr key={item.request_id}>
            <td>{titles.get(item.problem_id) ?? item.problem_id}</td>
            <td>{item.stage}</td>
            <td>{item.kind === 'hint' ? `查看提示（${item.source === 'rules' ? '規則備援' : 'AI'}）`
              : item.kind === 'advance' ? '解鎖階段'
                : `預測${item.correct ? '正確' : '未通過'}${item.first_attempt ? ' · 首答' : ''}`}</td>
            <td><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString('zh-TW')}</time></td>
          </tr>)}</tbody>
        </table>
      </section>}
    </div>
  )
}
