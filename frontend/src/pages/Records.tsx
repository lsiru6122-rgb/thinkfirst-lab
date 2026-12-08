import { ArrowRight, ChartNoAxesColumnIncreasing, ClipboardList, Lightbulb, ScanSearch } from 'lucide-react'
import { Link } from 'react-router-dom'
import { EmptyState } from '../components/States'

const diagnostics = [
  { title: '班級進度', text: '班級人數、完成率、未使用提示修復率', icon: ChartNoAxesColumnIncreasing },
  { title: '提示依賴', text: '各階提示的使用情況', icon: Lightbulb },
  { title: '錯誤類型', text: '確認後的錯誤分類與匿名班級彙整', icon: ScanSearch },
]

export function HistoryPage() {
  return (
    <div className="shell-width subpage">
      <div className="page-heading">
        <h1>學習歷程</h1>
        <p>回顧每次嘗試、提示階段、預測結果與 Think-First 思考指數。</p>
      </div>
      <EmptyState title="暫無學習紀錄">
        <p>提交紀錄與計分功能將於後續階段開放。</p>
        <Link className="button button-primary" to="/problems">前往題庫 <ArrowRight size={16} aria-hidden="true" /></Link>
      </EmptyState>
      <div className="record-fields" aria-label="學習紀錄欄位">
        <ClipboardList size={20} aria-hidden="true" />
        <span>測資結果 · 提示階段 · 有效修改 · 預測結果 · 思考指數 · 完成時間</span>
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
