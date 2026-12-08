import { Suspense, lazy, useState } from 'react'
import type { ReactNode } from 'react'
import { ArrowLeft, CodeXml, FlaskConical, Info, Lightbulb, LockKeyhole, Play, RotateCcw, Send, Terminal } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import type { Problem } from '../api'
import { useProblems } from '../api'
import { ConnectionError, Loading } from '../components/States'
import { TabBar } from '../components/TabBar'
import { NotFoundPage } from './Problems'

const PythonEditor = lazy(() => import('../components/PythonEditor'))

const starter = `def binary_search(arr, target):
    left, right = 0, len(arr) - 1

    while left < right:
        mid = (left + right) // 2
        if arr[mid] == target:
            return mid
        if arr[mid] < target:
            left = mid + 1
        else:
            right = mid - 1

    return -1
`

const practiceTabs = [
  { id: 'problem', label: '題目' },
  { id: 'editor', label: '編輯器' },
  { id: 'tutor', label: '導師' },
]

const resultTabs = [
  { id: 'execution', label: '執行輸出', message: '執行功能尚未開放。' },
  { id: 'ast', label: 'AST 候選行', message: 'AST 分析接上後，這裡會列出候選行與判斷依據。' },
  { id: 'trace', label: '變數追蹤', message: '變數追蹤列於後續開發。' },
]

export function PracticePage() {
  const { id } = useParams()
  const problems = useProblems()
  if (problems.status === 'loading') {
    return <div className="shell-width subpage"><Loading>正在載入練習室…</Loading></div>
  }
  if (problems.status === 'error') {
    return <div className="shell-width subpage"><ConnectionError /></div>
  }
  const problem = problems.data.find((item) => item.id === id)
  return problem ? <Workspace key={problem.id} problem={problem} /> : <NotFoundPage problem />
}

function Workspace({ problem }: { problem: Problem }) {
  const binarySearch = problem.id === 'binary-search'
  const initialCode = binarySearch ? starter : ''
  const [code, setCode] = useState(initialCode)
  const [activePane, setActivePane] = useState('problem')
  const [activeResult, setActiveResult] = useState('execution')
  const changed = code !== initialCode

  function resetCode() {
    if (window.confirm('要將編輯器還原到初始內容嗎？')) setCode(initialCode)
  }

  return (
    <div className="shell-width subpage practice">
      <Link className="back-link" to="/problems"><ArrowLeft size={16} aria-hidden="true" /> 返回題庫</Link>
      <div className="page-heading practice-heading">
        <div><h1>{problem.title}</h1><p>Python 除錯練習室</p></div>
        <span className="phase-tag"><FlaskConical size={16} aria-hidden="true" /> 介面預覽</span>
      </div>
      <div className="notice">
        <Info size={18} aria-hidden="true" />
        <span>目前可編輯 Python。執行、提交與提示將於後續階段開放。</span>
      </div>

      <TabBar id="practice" label="練習室面板" tabs={practiceTabs} active={activePane} onChange={setActivePane} className="practice-tabs" />
      <div className="practice-grid">
        <PracticePane id="problem" active={activePane}>
          <div className="panel-title"><h2>題目說明</h2><span className="difficulty">{problem.difficulty}</span></div>
          <div className="problem-detail">
            <p>{problem.description}</p>
            {binarySearch ? (
              <>
                <h3>輸入與輸出</h3>
                <p>給定無重複的升序整數陣列與目標值。找到時回傳索引，找不到時回傳 <code>-1</code>。</p>
                <h3>公開測資範例</h3>
                <dl className="sample-case">
                  <div><dt>輸入</dt><dd><code>arr=[5], target=5</code></dd></div>
                  <div><dt>預期回傳</dt><dd><code>0</code></dd></div>
                </dl>
              </>
            ) : <p className="muted">正式題意與公開測資將於下一階段補齊。</p>}
          </div>
        </PracticePane>

        <PracticePane id="editor" active={activePane} className="editor-panel">
          <div className="panel-title">
            <h2><CodeXml size={18} aria-hidden="true" /> 程式碼編輯器</h2>
            <span className="editor-language">Python</span>
          </div>
          <Suspense fallback={<div className="editor-loading">正在載入編輯器…</div>}>
            <PythonEditor value={code} onChange={setCode} />
          </Suspense>
          <div className="editor-actions">
            <button className="button button-primary" type="button" disabled><Play size={15} aria-hidden="true" /> 執行</button>
            <button className="button button-secondary" type="button" disabled><Send size={15} aria-hidden="true" /> 提交</button>
            <button className="button button-secondary reset-button" type="button" disabled={!changed} onClick={resetCode}>
              <RotateCcw size={15} aria-hidden="true" /> 重設
            </button>
          </div>
        </PracticePane>

        <PracticePane id="tutor" active={activePane}>
          <div className="panel-title"><h2><Lightbulb size={18} aria-hidden="true" /> AI 導師</h2></div>
          <div className="tutor-body">
            <ol className="stages" aria-label="提示階段">
              <li><span>L1</span> 概念定位反問</li>
              <li><span>L2</span> 動態反例</li>
              <li><span>L3</span> 自然語言邏輯拆解</li>
            </ol>
            <button className="button button-secondary hint-button" type="button" disabled><LockKeyhole size={15} aria-hidden="true" /> 索取提示</button>
            <fieldset className="prediction" disabled>
              <legend>輸出預測</legend>
              <label className="visually-hidden" htmlFor="prediction-answer">預測答案</label>
              <input id="prediction-answer" placeholder="請先取得提示" />
              <div className="prediction-actions">
                <button className="button button-secondary" type="button">驗證預測</button>
                <button className="button button-secondary" type="button">下一階</button>
              </div>
            </fieldset>
          </div>
        </PracticePane>
      </div>

      <section className="results-panel" aria-label="除錯結果">
        <TabBar id="result" label="除錯結果" tabs={resultTabs} active={activeResult} onChange={setActiveResult} />
        {resultTabs.map(({ id, message }) => (
          <div className="result-content" key={id} id={`result-panel-${id}`} role="tabpanel"
            hidden={activeResult !== id} aria-labelledby={`result-tab-${id}`} tabIndex={0}>
            <Terminal size={18} aria-hidden="true" /> {message}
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
