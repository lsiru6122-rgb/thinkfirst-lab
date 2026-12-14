import { useEffect, useState } from 'react'
import { apiError, joinClassroom, loadClassroom } from '../api'
import type { ClassroomIdentity } from '../api'

export function JoinClassroom() {
  const [classroom, setClassroom] = useState<ClassroomIdentity | null>(null)
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [changed, setChanged] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    void loadClassroom(controller.signal).then((value) => {
      if (!controller.signal.aborted) setClassroom((current) => current ?? value)
    }).catch((cause) => {
      if (!controller.signal.aborted) setError(apiError(cause).message)
    })
    return () => controller.abort()
  }, [])

  async function select(invite: string | null) {
    setBusy(true)
    setError('')
    try {
      setClassroom(await joinClassroom(invite))
      setCode('')
      setChanged(true)
    } catch (cause) {
      setError(apiError(cause).message)
    } finally {
      setBusy(false)
    }
  }

  return <details className="class-panel join-classroom">
    <summary>班級練習</summary>
    {classroom && <p className="muted" role={changed ? 'status' : undefined}>目前班級 {classroom.name}</p>}
    {changed && <p className="muted">「另開練習」會使用目前班級，已開始的練習保留原班級。</p>}
    <form className="class-form" onSubmit={(event) => { event.preventDefault(); void select(code.trim()) }}>
      <label>加入碼<input required value={code} maxLength={96} onChange={(event) => setCode(event.target.value)} /></label>
      <button className="button button-primary" type="submit" disabled={busy || !code.trim()}>加入班級</button>
      {classroom && <button className="button button-secondary" type="button" disabled={busy} onClick={() => void select(null)}>回預設班級</button>}
    </form>
    {error && <p className="state-line state-error" role="alert">{error}</p>}
  </details>
}
