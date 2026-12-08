import { BookOpen, CodeXml, History, House, School } from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { useEndpoint } from '../api'

const links = [
  { to: '/', label: '首頁', icon: House },
  { to: '/problems', label: '題庫', icon: BookOpen },
  { to: '/history', label: '學習歷程', icon: History },
  { to: '/teacher', label: '教師端', icon: School },
]

export function Shell() {
  const result = useEndpoint<{ status: 'ok' }>('/health')
  const labels = { ready: 'API 已連線', error: 'API 連線失敗', loading: '連線檢查中' }

  return (
    <>
      <a className="skip-link" href="#main-content">跳至主要內容</a>
      <header className="site-header">
        <div className="shell-width topbar">
          <Link className="brand" to="/" aria-label="ThinkFirst Lab 首頁">
            <span className="brand-mark"><CodeXml size={23} aria-hidden="true" /></span>
            <span>ThinkFirst<span className="brand-lab"> Lab</span></span>
          </Link>
          <nav className="main-nav" aria-label="主要導覽">
            {links.map(({ to, label, icon: Icon }) => (
              <NavLink end to={to} key={to}>
                <Icon size={16} aria-hidden="true" />
                {label}
              </NavLink>
            ))}
          </nav>
          <span className="health" data-state={result.status} role="status">
            <span className="health-dot" aria-hidden="true" />
            {labels[result.status]}
          </span>
        </div>
      </header>
      <main id="main-content" tabIndex={-1}>
        <Outlet />
      </main>
      <footer className="site-footer">
        <div className="shell-width footer-inner">
          <span>ThinkFirst Lab · Coding 101 2027</span>
          <span>第二階段 · 除錯練習</span>
        </div>
      </footer>
    </>
  )
}
