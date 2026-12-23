import {
  BarChart3,
  BookOpen,
  Inbox,
  LayoutGrid,
  Moon,
  Plus,
  Sun,
  X,
} from 'lucide-react'
import type { HealthStatus, View } from '../types'
import { OPERATORS, getInitials } from '../utils/format'

interface SidebarProps {
  view: View
  navigate: (view: View, ticketId?: string) => void
  mobileOpen: boolean
  close: () => void
  openCount: number
  escalatedCount: number
  operator: string
  onOperatorChange: (name: string) => void
  theme: 'light' | 'dark'
  onToggleTheme: () => void
  health: HealthStatus
  source: 'api' | 'fallback'
}

export function Sidebar({
  view,
  navigate,
  mobileOpen,
  close,
  openCount,
  escalatedCount,
  operator,
  onOperatorChange,
  theme,
  onToggleTheme,
  health,
  source,
}: SidebarProps) {
  const isHostedDemo = import.meta.env.VITE_HOSTED_DEMO === 'true'
  const nav = [
    { id: 'inbox' as View, label: 'Inbox', icon: Inbox, count: openCount },
    { id: 'overview' as View, label: 'Overview', icon: LayoutGrid },
    { id: 'knowledge' as View, label: 'Knowledge Base', icon: BookOpen },
    { id: 'analytics' as View, label: 'Analytics', icon: BarChart3 },
  ]

  const engine =
    health.mode === 'AI' ? 'Live AI' : health.mode === 'CrewAI' ? 'CrewAI' : 'Keyword rules'
  const engineLabel =
    source === 'api' && health.storage === 'Browser session'
      ? `Browser demo · ${engine}`
      : source === 'api'
      ? `${health.storage === 'sqlite' ? 'SQLite' : 'Memory'} · ${engine}`
      : 'Offline fallback'

  return (
    <>
      <aside className={`sidebar ${mobileOpen ? 'sidebar-open' : ''}`}>
        <div className="sidebar-brand">
          <button
            type="button"
            className="brand-trigger"
            onClick={() => {
              navigate('inbox')
              close()
            }}
          >
            <span className="brand-logo" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none">
                <path
                  d="M6.5 8.5h7a2.5 2.5 0 0 1 0 5H10"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <path
                  d="M10 13.5l5.5 3.5"
                  stroke="#3B82F6"
                  strokeWidth="2"
                  strokeLinecap="round"
                />
                <circle cx="7.5" cy="16.5" r="1.5" fill="currentColor" />
              </svg>
            </span>
            <span className="brand-copy">
              <strong>ResolveAI</strong>
              <small>{isHostedDemo ? 'Demo workspace' : 'Support Ops'}</small>
            </span>
          </button>
          <button
            type="button"
            className="sidebar-close"
            onClick={close}
            aria-label="Close navigation"
          >
            <X size={18} />
          </button>
        </div>

        <div className="sidebar-cta">
          <button
            type="button"
            className="btn btn-primary btn-full"
            onClick={() => {
              navigate('new-ticket')
              close()
            }}
          >
            <Plus size={15} />
            <span>New Ticket</span>
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Primary navigation">
          <span className="nav-section-label">Workspace</span>
          {nav.map((item) => {
            const Icon = item.icon
            const isActive =
              view === item.id ||
              ((view === 'ticket' || view === 'new-ticket') && item.id === 'inbox')
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-link ${isActive ? 'active' : ''}`}
                onClick={() => {
                  navigate(item.id)
                  close()
                }}
              >
                <Icon size={16} />
                <span className="nav-link-text">{item.label}</span>
                {typeof item.count === 'number' && (
                  <span className="nav-count">{item.count}</span>
                )}
              </button>
            )
          })}
        </nav>

        <div className="sidebar-spacer" />

        <div className="sidebar-telemetry">
          {isHostedDemo && (
            <a className="nav-link" href="/workspace">Private workspace sign-in</a>
          )}
          <div className="telemetry-row">
            <span className={`status-dot ${source === 'api' ? 'online' : 'offline'}`} />
            <span className="telemetry-label">{engineLabel}</span>
          </div>
          <div className="telemetry-meta">
            <span>{escalatedCount} escalated</span>
            <span>·</span>
            <span>{health.max_concurrency} slots</span>
          </div>
        </div>

        <div className="sidebar-footer">
          <div className="operator-switch">
            <span className="operator-avatar">{getInitials(operator)}</span>
            <div className="operator-select-wrap">
              <label htmlFor="operator-select">{isHostedDemo ? 'Demo operator' : 'Active operator'}</label>
              <select
                id="operator-select"
                value={operator}
                onChange={(e) => onOperatorChange(e.target.value)}
              >
                {OPERATORS.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              className="theme-toggle"
              onClick={onToggleTheme}
              aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}
              title={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}
            >
              {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
            </button>
          </div>
        </div>
      </aside>

      {mobileOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          onClick={close}
          aria-label="Close navigation menu"
        />
      )}
    </>
  )
}
