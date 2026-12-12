import { useMemo, useState } from 'react'
import { Plus, Search, SlidersHorizontal } from 'lucide-react'
import type { Ticket, View } from '../types'
import { OPERATORS, priorityRank } from '../utils/format'
import { TicketTable } from './TicketTable'

interface InboxViewProps {
  tickets: Ticket[]
  quickSearch: string
  onQuickSearch: (val: string) => void
  navigate: (view: View, ticketId?: string) => void
}

const STATUS_TABS = ['All', 'In Review', 'Escalated', 'Resolved'] as const

export function InboxView({
  tickets,
  quickSearch,
  onQuickSearch,
  navigate,
}: InboxViewProps) {
  const [statusTab, setStatusTab] = useState<string>('All')
  const [priorityFilter, setPriorityFilter] = useState<string>('All')
  const [categoryFilter, setCategoryFilter] = useState<string>('All')
  const [assigneeFilter, setAssigneeFilter] = useState<string>('All')
  const [sortBy, setSortBy] = useState<'newest' | 'priority' | 'confidence'>('newest')

  const categories = useMemo(
    () => Array.from(new Set(tickets.map((t) => t.category))).sort(),
    [tickets]
  )

  const counts = useMemo(
    () => ({
      All: tickets.length,
      'In Review': tickets.filter((t) => t.status === 'In Review').length,
      Escalated: tickets.filter((t) => t.status === 'Escalated').length,
      Resolved: tickets.filter((t) => t.status === 'Resolved').length,
    }),
    [tickets]
  )

  const filtered = useMemo(() => {
    const q = quickSearch.trim().toLowerCase()
    const list = tickets.filter((t) => {
      if (statusTab !== 'All' && t.status !== statusTab) return false
      if (priorityFilter !== 'All' && t.priority !== priorityFilter) return false
      if (categoryFilter !== 'All' && t.category !== categoryFilter) return false
      if (assigneeFilter !== 'All') {
        if (assigneeFilter === 'Unassigned' && t.assignee) return false
        if (assigneeFilter !== 'Unassigned' && t.assignee !== assigneeFilter) return false
      }
      if (q) {
        const hay =
          `${t.id} ${t.subject} ${t.message} ${t.customer.name} ${t.customer.email} ${t.category} ${t.assignee || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })

    return [...list].sort((a, b) => {
      if (sortBy === 'priority') {
        return priorityRank(a.priority) - priorityRank(b.priority)
      }
      if (sortBy === 'confidence') {
        return a.confidence - b.confidence
      }
      return new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    })
  }, [
    tickets,
    statusTab,
    priorityFilter,
    categoryFilter,
    assigneeFilter,
    quickSearch,
    sortBy,
  ])

  const hasFilters =
    statusTab !== 'All' ||
    priorityFilter !== 'All' ||
    categoryFilter !== 'All' ||
    assigneeFilter !== 'All' ||
    quickSearch.trim() !== ''

  const clearFilters = () => {
    setStatusTab('All')
    setPriorityFilter('All')
    setCategoryFilter('All')
    setAssigneeFilter('All')
    onQuickSearch('')
  }

  return (
    <div className="page-stack">
      <div className="inbox-header-strip">
        <div className="status-tabs" role="tablist" aria-label="Filter by status">
          {STATUS_TABS.map((tab) => (
            <button
              key={tab}
              type="button"
              role="tab"
              aria-selected={statusTab === tab}
              className={`status-tab ${statusTab === tab ? 'active' : ''}`}
              onClick={() => setStatusTab(tab)}
            >
              <span>{tab === 'In Review' ? 'Needs Review' : tab}</span>
              <span className="tab-count">{counts[tab]}</span>
            </button>
          ))}
        </div>

        <button
          type="button"
          className="btn btn-primary btn-sm"
          onClick={() => navigate('new-ticket')}
        >
          <Plus size={14} />
          <span>New Ticket</span>
        </button>
      </div>

      <section className="card table-card">
        <div className="inbox-toolbar">
          <div className="search-input">
            <Search size={14} />
            <input
              type="search"
              value={quickSearch}
              onChange={(e) => onQuickSearch(e.target.value)}
              placeholder="Filter by ticket ID, customer, subject, or keyword…"
              aria-label="Filter inbox tickets"
            />
          </div>

          <div className="toolbar-controls">
            <label className="select-pill">
              <SlidersHorizontal size={13} />
              <select
                value={priorityFilter}
                onChange={(e) => setPriorityFilter(e.target.value)}
                aria-label="Filter by priority"
              >
                <option value="All">All priorities</option>
                <option value="Urgent">Urgent</option>
                <option value="High">High</option>
                <option value="Medium">Medium</option>
                <option value="Low">Low</option>
              </select>
            </label>

            <label className="select-pill">
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                aria-label="Filter by category"
              >
                <option value="All">All categories</option>
                {categories.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </label>

            <label className="select-pill">
              <select
                value={assigneeFilter}
                onChange={(e) => setAssigneeFilter(e.target.value)}
                aria-label="Filter by assignee"
              >
                <option value="All">All assignees</option>
                <option value="Unassigned">Unassigned</option>
                {OPERATORS.map((op) => (
                  <option key={op} value={op}>
                    {op}
                  </option>
                ))}
              </select>
            </label>

            <label className="select-pill">
              <select
                value={sortBy}
                onChange={(e) =>
                  setSortBy(e.target.value as 'newest' | 'priority' | 'confidence')
                }
                aria-label="Sort tickets"
              >
                <option value="newest">Sort: Newest</option>
                <option value="priority">Sort: Priority</option>
                <option value="confidence">Sort: Lowest confidence</option>
              </select>
            </label>
          </div>
        </div>

        <div className="table-meta-bar">
          <span>
            Showing <strong>{filtered.length}</strong> of {tickets.length} tickets
          </span>
          {hasFilters && (
            <button type="button" className="link-reset" onClick={clearFilters}>
              Clear filters
            </button>
          )}
        </div>

        {filtered.length > 0 ? (
          <TicketTable tickets={filtered} navigate={navigate} />
        ) : (
          <div className="empty-box">
            <Search size={24} />
            <h3>No matching tickets</h3>
            <p>Adjust your search or status filters to see other tickets in the queue.</p>
            {hasFilters && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={clearFilters}
              >
                Reset filters
              </button>
            )}
          </div>
        )}
      </section>
    </div>
  )
}
