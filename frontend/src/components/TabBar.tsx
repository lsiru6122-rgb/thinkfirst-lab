import type { KeyboardEvent } from 'react'

type Tab = { id: string; label: string }

export function TabBar({
  id,
  label,
  tabs,
  active,
  onChange,
  className = '',
}: {
  id: string
  label: string
  tabs: readonly Tab[]
  active: string
  onChange: (id: string) => void
  className?: string
}) {
  function handleKeys(event: KeyboardEvent<HTMLDivElement>) {
    const current = tabs.findIndex((tab) => tab.id === active)
    let next: number
    switch (event.key) {
      case 'ArrowRight':
        next = (current + 1) % tabs.length
        break
      case 'ArrowLeft':
        next = (current - 1 + tabs.length) % tabs.length
        break
      case 'Home':
        next = 0
        break
      case 'End':
        next = tabs.length - 1
        break
      default:
        return
    }
    event.preventDefault()
    onChange(tabs[next].id)
    event.currentTarget.querySelectorAll('button')[next]?.focus()
  }

  return (
    <div className={`tabbar ${className}`} role="tablist" aria-label={label} onKeyDown={handleKeys}>
      {tabs.map((tab) => (
        <button
          type="button"
          key={tab.id}
          id={`${id}-tab-${tab.id}`}
          role="tab"
          aria-selected={active === tab.id}
          aria-controls={`${id}-panel-${tab.id}`}
          tabIndex={active === tab.id ? 0 : -1}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  )
}
