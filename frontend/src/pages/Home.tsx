import { ArrowDown, ArrowRight, Code2, ListChecks, ScanSearch, Terminal } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useProblems } from '../api'
import { ProblemGrid } from '../components/ProblemGrid'
import { ConnectionError, Loading } from '../components/States'

const steps = [
  { title: '觀察線索', icon: ScanSearch, text: '看執行結果與 AST 候選行，找出值得檢查的地方。' },
  { title: '預測並驗證', icon: ListChecks, text: '先推演反例的輸出，答對後解鎖下一階提示。' },
  { title: '修正並回顧', icon: Code2, text: '提交修改後，回顧嘗試過程與 Think-First 思考指數。' },
]

export function HomePage() {
  const problems = useProblems()

  return (
    <div className="shell-width home">
      <section className="hero" aria-labelledby="home-title">
        <div className="hero-intro">
          <span className="hero-label"><Terminal size={15} aria-hidden="true" /> Python 除錯練習室</span>
          <h1 id="home-title">先思考，<br /><em>再除錯。</em></h1>
          <p>從失敗的測資出發，先預測程式會怎麼跑，再一步步找出原因。</p>
          <div className="hero-actions">
            <Link className="button button-bright" to="/problems">
              瀏覽題庫 <ArrowRight size={17} aria-hidden="true" />
            </Link>
            <a className="button button-ghost" href="#workflow">
              練習流程 <ArrowDown size={16} aria-hidden="true" />
            </a>
          </div>
        </div>

        <figure className="code-preview">
          <figcaption>
            <span><Code2 size={16} aria-hidden="true" /> binary_search.py</span>
            <span className="code-preview-label">二分搜尋 · 公開範例</span>
          </figcaption>
          <pre aria-label="二分搜尋初始碼節錄"><code>
            <span className="code-row"><span className="code-number" aria-hidden="true">1</span><span><b>def</b> <i>binary_search</i>(arr, target):</span></span>
            <span className="code-row"><span className="code-number" aria-hidden="true">2</span><span>    left, right = <u>0</u>, len(arr) - <u>1</u></span></span>
            <span className="code-row code-highlight"><span className="code-number" aria-hidden="true">3</span><span>    <b>while</b> left &lt; right:</span></span>
            <span className="code-row"><span className="code-number" aria-hidden="true">4</span><span>        mid = (left + right) // <u>2</u></span></span>
            <span className="code-row"><span className="code-number" aria-hidden="true">5</span><span className="code-comment">        # …</span></span>
          </code></pre>
          <div className="code-preview-case">
            <span><span className="case-label">測資</span> <code>[5], target=5</code></span>
            <span><span className="case-label">預期回傳</span> <code>0</code></span>
          </div>
        </figure>
      </section>

      <section className="home-section" aria-labelledby="types-title">
        <div className="section-heading">
          <div>
            <h2 id="types-title">選擇練習題型</h2>
            <p>從常見的 Python 邏輯錯誤開始練習。</p>
          </div>
          <Link className="text-link" to="/problems">查看完整題庫 <ArrowRight size={16} aria-hidden="true" /></Link>
        </div>
        {problems.status === 'ready' && <ProblemGrid problems={problems.data} />}
        {problems.status === 'loading' && <Loading>正在載入題型…</Loading>}
        {problems.status === 'error' && <ConnectionError />}
      </section>

      <section className="home-section workflow" id="workflow" aria-labelledby="workflow-title">
        <div className="section-heading">
          <div>
            <h2 id="workflow-title">練習流程</h2>
            <p>可先執行測資、查看候選行及追蹤變數。預測解鎖與思考指數將於後續階段開放。</p>
          </div>
        </div>
        <ol className="workflow-grid">
          {steps.map(({ title, icon: Icon, text }) => (
            <li key={title}>
              <span className="workflow-icon"><Icon size={21} aria-hidden="true" /></span>
              <div><h3>{title}</h3><p>{text}</p></div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
