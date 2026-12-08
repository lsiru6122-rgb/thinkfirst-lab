import { CircleAlert, CircleHelp } from 'lucide-react'
import type { ReactNode } from 'react'

export function Loading({ children }: { children: ReactNode }) {
  return <p className="state-line" role="status">{children}</p>
}

export function ConnectionError() {
  return (
    <div className="state-line state-error" role="alert">
      <CircleAlert size={18} aria-hidden="true" />
      <span>題庫暫時無法載入。請確認 API 服務已啟動後重新整理。</span>
    </div>
  )
}

export function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="empty-state">
      <span className="empty-icon"><CircleHelp size={24} aria-hidden="true" /></span>
      <h2>{title}</h2>
      {children}
    </div>
  )
}
