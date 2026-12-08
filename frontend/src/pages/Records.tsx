import { ArrowRight, ChartNoAxesColumnIncreasing, ClipboardList, Lightbulb, ScanSearch } from 'lucide-react'
import { Link } from 'react-router-dom'
import { statusText, useHistory, useProblems } from '../api'
import { EmptyState, Loading } from '../components/States'

const diagnostics = [
  { title: '班級進度', text: '班級人數、完成率、未使用提示修復率', icon: ChartNoAxesColumnIncreasing },
  { title: '提示依賴', text: '各階提示的使用情況', icon: Lightbulb },
  { title: '錯誤類型', text: '確認後的錯誤分類與匿名班級彙整', icon: ScanSearch },
]

export function HistoryPage() {
  const history = useHistory()
  const catalog = useProblems()
  const titles = new Map(catalog.status === 'ready' ? catalog.data.map((item) => [item.id, item.title]) : [])
  return (
    <div className="shell-width subpage">
      <div className="page-heading">
        <h1>學習歷程</h1>
        <p>回顧此瀏覽器匿名階段的執行、提交與 AST 結構變化。Think-First 思考指數將於後續階段開放。</p>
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
              <th scope="col">測資通過</th><th scope="col">AST 結構</th><th scope="col">完成時間</th></tr></thead>
            <tbody>
              {history.data.events.map((item) => (
                <tr key={item.run_id}>
                  <td><Link className="text-link" to={`/practice/${item.problem_id}`}>{titles.get(item.problem_id) ?? item.problem_id}</Link></td>
                  <td>{item.mode === 'submit' ? '提交' : '執行'}</td>
                  <td>{statusText[item.status]}</td>
                  <td>{item.total ? `${item.passed}／${item.total}` : '未執行'}</td>
                  <td>{item.ast_changed === null ? '無 AST' : item.ast_changed ? '有變動' : '無變動'}</td>
                  <td><time dateTime={item.finished_at}>{new Date(item.finished_at).toLocaleString('zh-TW')}</time></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="record-fields" aria-label="後續學習紀錄欄位">
        <ClipboardList size={20} aria-hidden="true" />
        <span>待開放的紀錄 · 提示階段、有效修改、預測結果、思考指數</span>
      </div>
    </div>
  )
}

export function TeacherPage() {
  return (
    <div className="shell-width subpage">
      <div className="page-heading">
        <h1>教師診斷</h1>
        <p>查看班級常見的卡關點，作為課堂回顧依據。</p>
      </div>
      <EmptyState title="暫無班級資料">
        <p>教師登入、題目篩選與匿名統計將於後續階段開放。</p>
      </EmptyState>
      <ul className="diagnostic-grid" aria-label="規劃的教師診斷項目">
        {diagnostics.map(({ title, text, icon: Icon }) => (
          <li key={title}>
            <span className="workflow-icon"><Icon size={21} aria-hidden="true" /></span>
            <div><h2>{title}</h2><p>{text}</p></div>
          </li>
        ))}
      </ul>
    </div>
  )
}
