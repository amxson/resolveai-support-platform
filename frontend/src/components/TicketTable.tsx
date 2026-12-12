import { ArrowRight } from 'lucide-react'
import type { Ticket, View } from '../types'
import { formatRelativeTime } from '../utils/format'

export function TicketTable({
  tickets,
  navigate,
  compact = false,
}: {
  tickets: Ticket[]
  navigate: (view: View, ticketId?: string) => void
  compact?: boolean
}) {
  return (
    <div className={`table-scroll ${compact ? 'table-compact' : ''}`}>
      <table className="data-table">
        <thead>
          <tr>
            <th>Ticket</th>
            <th>Subject &amp; Category</th>
            {!compact && <th>Customer</th>}
            <th>Priority</th>
            <th>Status</th>
            {!compact && <th>Assignee</th>}
            {!compact && <th>Confidence</th>}
            {!compact && <th>Updated</th>}
            <th aria-label="Open" />
          </tr>
        </thead>
        <tbody>
          {tickets.map((ticket) => (
            <tr
              key={ticket.id}
              onClick={() => navigate('ticket', ticket.id)}
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  navigate('ticket', ticket.id)
                }
              }}
            >
              <td>
                <span className="mono-id">{ticket.id}</span>
              </td>
              <td>
                <div className="cell-stack">
                  <strong className="cell-title">{ticket.subject}</strong>
                  <span className="cell-sub">
                    {compact
                      ? `${ticket.customer.name} · ${ticket.category}`
                      : ticket.category}
                  </span>
                </div>
              </td>
              {!compact && (
                <td>
                  <div className="customer-inline">
                    <span className="mini-avatar">{ticket.customer.initials}</span>
                    <div className="cell-stack">
                      <span className="cell-name">{ticket.customer.name}</span>
                      <span className="cell-sub">
                        {ticket.customer.plan} · {ticket.channel}
                      </span>
                    </div>
                  </div>
                </td>
              )}
              <td>
                <span className={`badge badge-priority-${ticket.priority.toLowerCase()}`}>
                  <i />
                  {ticket.priority}
                </span>
              </td>
              <td>
                <span
                  className={`badge badge-status-${ticket.status
                    .toLowerCase()
                    .replace(/\s+/g, '-')}`}
                >
                  {ticket.status}
                </span>
              </td>
              {!compact && (
                <td>
                  <span className="assignee-text">
                    {ticket.assignee || 'Unassigned'}
                  </span>
                </td>
              )}
              {!compact && (
                <td>
                  <div className="confidence-inline">
                    <span className="mono-num">{ticket.confidence}%</span>
                    <span className="bar-track">
                      <span
                        className="bar-fill"
                        style={{ width: `${ticket.confidence}%` }}
                      />
                    </span>
                  </div>
                </td>
              )}
              {!compact && (
                <td>
                  <span className="muted-time">{formatRelativeTime(ticket.updated_at)}</span>
                </td>
              )}
              <td className="row-chevron">
                <ArrowRight size={14} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
