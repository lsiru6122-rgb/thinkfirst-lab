import { ArrowLeft, ArrowRight, Crosshair, Terminal } from 'lucide-react'
import type { ReactNode } from 'react'
import { inputExample, statusText } from '../api'
import type { ProblemDetail, RunResult, TraceStep } from '../api'

type FocusLine = (line: number, column?: number) => void
const traceEvents: Record<TraceStep['event'], string> = {
  call: '進入函式', return: '離開函式', line: '即將執行', loop: '進入迴圈', condition: '條件判斷',
}

export function ResultPlaceholder({ children }: { children: ReactNode }) {
  return <p className="result-placeholder"><Terminal size={17} aria-hidden="true" /> {children}</p>
}

export function ExecutionResults({ result, problem, focusLine }: {
  result: RunResult | null; problem: ProblemDetail; focusLine?: FocusLine
}) {
  if (!result) return <ResultPlaceholder>執行後可查看公開測資的實際回傳值、輸出與耗時。</ResultPlaceholder>
  if (result.syntax_error) {
    const issue = result.syntax_error
    return (
      <div className="result-message" role="status" data-tone="error">
        <strong>Python 語法錯誤</strong>
        <span>{issue.line ? `第 ${issue.line} 行` : ''}{issue.column ? `，第 ${issue.column} 欄` : ''} {issue.message}</span>
        {issue.line && focusLine && (
          <button className="button button-secondary compact" type="button" onClick={() => focusLine(issue.line!, issue.column ?? 1)}>
            <Crosshair size={15} aria-hidden="true" /> 定位語法錯誤
          </button>
        )}
      </div>
    )
  }
  const publicPass = result.public_results.filter((item) => item.status === 'passed').length
  return (
    <>
      <div className="result-message" role="status" data-tone={result.status === 'passed' ? 'ok' : 'error'}>
        <strong>{result.completed ? '提交通過，練習已完成' : statusText[result.status]}</strong>
        <span>公開測資 {publicPass}／{result.public_results.length} 通過</span>
        {result.mode === 'submit' && <span>提交總計 {result.passed}／{result.total} 通過</span>}
        {result.elapsed_ms !== null && <span>公開測資執行耗時 {result.elapsed_ms} ms</span>}
      </div>
      <ul className="case-results" aria-label="公開測資結果">
        {result.public_results.map((item) => (
          <li key={item.case_id}>
            <div className="case-result-heading">
              <h3>{item.case.label}</h3>
              <span className="case-status" data-passed={item.status === 'passed'}>{statusText[item.status]}</span>
            </div>
            <dl className="case-values">
              <div><dt>輸入</dt><dd><code>{inputExample(problem, item.case)}</code></dd></div>
              <div><dt>預期回傳</dt><dd><code>{JSON.stringify(item.case.expected)}</code></dd></div>
              <div><dt>實際回傳</dt><dd><code>{item.actual === null ? '無回傳值' : JSON.stringify(item.actual)}</code></dd></div>
            </dl>
            <p className="case-detail">
              {item.elapsed_ms !== null && `${item.elapsed_ms} ms`}
              {item.error && <> · {item.error.type}{item.error.line && `（第 ${item.error.line} 行）`}</>}
              {item.status === 'timeout' && ' · 已終止本次測資'}
            </p>
            <details>
              <summary>標準輸出</summary>
              <pre>{item.stdout || '（無輸出）'}</pre>
            </details>
          </li>
        ))}
      </ul>
    </>
  )
}

export function AstResults({ result, problem, focusLine }: {
  result: RunResult | null; problem: ProblemDetail; focusLine?: FocusLine
}) {
  if (!result) return <ResultPlaceholder>執行後會列出可檢查的程式行。</ResultPlaceholder>
  if (result.syntax_error) return <ResultPlaceholder>請先依執行輸出的行列修正語法。</ResultPlaceholder>
  return (
    <>
      <p className="result-caption">
        AST 結構{result.ast_changed ? '已變動' : '與上一次有效版本相同'}。候選行可用來檢查程式，測資失敗顯示在執行輸出。
      </p>
      {result.diagnostics.length === 0 && <ResultPlaceholder>這次沒有符合題目規則的候選行。</ResultPlaceholder>}
      <ul className="diagnostic-results">
        {result.diagnostics.map((item) => (
          <li key={`${item.rule_id}-${item.line}-${item.column}`}>
            <span className="candidate-label">候選風險 · 第 {item.line} 行</span>
            <p>{item.reason}</p>
            <p className="muted">
              {item.evidence.length > 0
                ? '對照公開測資：' + item.evidence.map((evidence) =>
                  `${problem.public_cases.find((test) => test.id === evidence.case_id)?.label}（${statusText[evidence.status]}）`
                ).join('、')
                : '目前只有靜態候選線索。'}
            </p>
            {focusLine && (
              <button className="button button-secondary compact" type="button" onClick={() => focusLine(item.line, item.column)}>
                <Crosshair size={15} aria-hidden="true" /> 定位第 {item.line} 行
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}

export function TraceResults({ result, problem, selection, changeSelection, cursor, moveCursor, busy, focusLine }: {
  result: RunResult | null; problem: ProblemDetail; selection: string; changeSelection: (id: string) => void
  cursor: number; moveCursor: (step: number) => void; busy: boolean; focusLine?: FocusLine
}) {
  const trace = result?.trace
  const step = trace?.steps[cursor]
  const currentCase = problem.public_cases.find((item) => item.id === trace?.case_id)
  return (
    <>
      <label className="trace-select">
        追蹤測資（下次執行）
        <select value={selection} onChange={(event) => changeSelection(event.target.value)} disabled={busy}>
          {problem.public_cases.map((item) => <option value={item.id} key={item.id}>{item.label}</option>)}
        </select>
      </label>
      {!step || !trace ? <ResultPlaceholder>目前沒有可顯示的追蹤步驟。</ResultPlaceholder> : (
        <div className="trace-view">
          <div className="trace-toolbar">
            <button type="button" className="button button-secondary compact" onClick={() => moveCursor(cursor - 1)} disabled={cursor === 0}>
              <ArrowLeft size={15} aria-hidden="true" /> 上一步
            </button>
            <span role="status">{currentCase?.label} · 步驟 {cursor + 1}／{trace.steps.length}</span>
            <button type="button" className="button button-secondary compact" onClick={() => moveCursor(cursor + 1)} disabled={cursor + 1 === trace.steps.length}>
              下一步 <ArrowRight size={15} aria-hidden="true" />
            </button>
          </div>
          <p><strong>第 {step.line} 行 · {traceEvents[step.event]}</strong> · <code>{step.function}</code> · 函式深度 {step.depth + 1}</p>
          {step.condition !== null && <p>條件結果 <strong>{step.condition ? '真（True）' : '假（False）'}</strong></p>}
          <dl className="trace-values">
            {Object.entries(step.variables).map(([name, value]) => (
              <div key={name}><dt><code>{name}</code></dt><dd><code>{JSON.stringify(value)}</code></dd></div>
            ))}
          </dl>
          {Object.keys(step.variables).length === 0 && <p className="muted">此步驟沒有可顯示的變數。</p>}
          {trace.truncated && <p className="muted">已達追蹤限制，僅顯示已記錄的步驟。</p>}
          {focusLine && (
            <button className="button button-secondary compact" type="button" onClick={() => focusLine(step.line)}>
              <Crosshair size={15} aria-hidden="true" /> 定位目前行
            </button>
          )}
        </div>
      )}
    </>
  )
}
