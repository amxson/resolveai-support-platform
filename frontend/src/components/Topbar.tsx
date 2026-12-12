import { useEffect, useRef, useState } from 'react'
import { Bell, Menu, Plus, Search } from 'lucide-react'
import type { Ticket, View } from '../types'
import { formatRelativeTime } from '../utils/format'

const VIEW_META: Record<View, { title: string; subtitle: string }> = {
  inbox: { title: 'Inbox', subtitle: 'Triage, inspect, and approve customer replies' },
  overview: { title: 'Overview', subtitle: 'Live queue posture and runtime guardrails' },
  'new-ticket': { title: 'New Ticket', subtitle: 'Submit an issue through the 5-stage pipeline' },
  ticket: { title: 'Ticket Detail', subtitle: 'Evidence, draft review, and audit trail' },
  knowledge: { title: 'Knowledge Base', subtitle: 'Policy documents used for grounded retrieval' },
  analytics: { title: 'Analytics', subtitle: 'Queue metrics and stage execution performance' },
}

interface TopbarProps {
  view: View
  ticketId?: string
  quickSearch: string
  onQuickSearch: (value: string) => void
  onMenuOpen: () => void
  attentionTickets: Ticket[]
  navigate: (view: View, ticketId?: string) => void
}

export function Topbar({
  view,
  ticketId,
  quickSearch,
  onQuickSearch,
  onMenuOpen,
  attentionTickets,
  navigate,
}: TopbarProps) {
  const [notifOpen, setNotifOpen] = useState(false)
  const popRef = useRef<HTMLDivElement>(null)
  const meta = VIEW_META[view]

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (popRef.current && !popRef.current.contains(e.target as Node)) {
        setNotifOpen(false)
      }
    }
    document.addEventListener('mousedown', onDocClick)
    return () => document.removeEventListener('mousedown', onDocClick)
  }, [])

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={onMenuOpen}
          aria-label="Open navigation"
        >
          <Menu size={18} />
        </button>
        <div className="topbar-heading">
          <div className="topbar-title-row">
            <h1>{view === 'ticket' && ticketId ? ticketId : meta.title}</h1>
            <span className="topbar-sep">/</span>
            <p>{meta.subtitle}</p>
          </div>
        </div>
      </div>

      <div className="topbar-right">
        <div className="topbar-search">
          <Search size={14} />
          <input
            type="search"
            value={quickSearch}
            onChange={(e) => {
              onQuickSearch(e.target.value)
              if (view !== 'inbox') navigate('inbox')
            }}
            placeholder="Search tickets, IDs, customers…"
            aria-label="Quick search tickets"
          />
        </div>

        <div className="notif-wrap" ref={popRef}>
          <button
            type="button"
            className="icon-btn"
            onClick={() => setNotifOpen((open) => !open)}
            aria-label="Open attention queue"
            aria-expanded={notifOpen}
          >
            <Bell size={16} />
            {attentionTickets.length > 0 && (
              <span className="icon-badge">{attentionTickets.length}</span>
            )}
          </button>

          {notifOpen && (
            <div className="popover" role="dialog" aria-label="Attention queue">
              <div className="popover-head">
                <strong>Needs review &amp; escalated</strong>
                <span>{attentionTickets.length} open</span>
              </div>
              {attentionTickets.length === 0 ? (
                <div className="popover-empty">All caught up. No open escalations.</div>
              ) : (
                <ul className="popover-list">
                  {attentionTickets.slice(0, 6).map((item) => (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => {
                          setNotifOpen(false)
                          navigate('ticket', item.id)
                        }}
                      >
                        <div className="popover-item-top">
                          <span className="mono-id">{item.id}</span>
                          <span className={`badge badge-priority-${item.priority.toLowerCase()}`}>
                            {item.priority}
                          </span>
                        </div>
                        <strong>{item.subject}</strong>
                        <small>
                          {item.customer.name} · {formatRelativeTime(item.updated_at)}
                        </small>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        <button
          type="button"
          className="btn btn-primary btn-sm topbar-new-btn"
          onClick={() => navigate('new-ticket')}
        >
          <Plus size={14} />
          <span>New</span>
        </button>
      </div>
    </header>
  )
}
