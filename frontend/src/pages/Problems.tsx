import { ArrowLeft, ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useHistory, useProblems } from '../api'
import { ProblemGrid } from '../components/ProblemGrid'
import { JoinClassroom } from '../components/JoinClassroom'
import { ConnectionError, EmptyState, Loading } from '../components/States'

export function ProblemsPage() {
  const problems = useProblems()
  const history = useHistory(1)

  return (
    <div className="shell-width subpage">
      <Link className="back-link" to="/"><ArrowLeft size={16} aria-hidden="true" /> 首頁</Link>
      <div className="page-heading">
        <h1>題庫</h1>
        <p>選一個題型，進入 Python 練習室。</p>
      </div>
      <JoinClassroom />
      <section aria-label="題型清單">
        {problems.status === 'ready' && <ProblemGrid problems={problems.data} completed={history.status === 'ready' ? history.data.completed_problems : []} />}
        {problems.status === 'loading' && <Loading>正在載入題庫…</Loading>}
        {problems.status === 'error' && <ConnectionError />}
      </section>
    </div>
  )
}

export function NotFoundPage({ problem = false }: { problem?: boolean }) {
  return (
    <div className="shell-width subpage">
      <div className="page-heading">
        <h1>{problem ? '找不到這個題型' : '找不到這個頁面'}</h1>
      </div>
      <EmptyState title="從題庫繼續">
        <Link className="button button-primary" to="/problems">返回題庫 <ArrowRight size={16} aria-hidden="true" /></Link>
      </EmptyState>
    </div>
  )
}
