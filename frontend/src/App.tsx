import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  addTicketNote,
  approveTicket,
  createKnowledgeArticle,
  createTicket,
  deleteKnowledgeArticle,
  loadPlatformData,
  reanalyzeTicket,
  updateKnowledgeArticle,
  updateTicket,
} from './api'
import { AnalyticsView } from './components/AnalyticsView'
import { InboxView } from './components/InboxView'
import { KnowledgeBaseView } from './components/KnowledgeBaseView'
import { NewTicketView } from './components/NewTicketView'
import { OverviewView } from './components/OverviewView'
import { Sidebar } from './components/Sidebar'
import { TicketDetailView } from './components/TicketDetailView'
import { ToastStack } from './components/Toast'
import { Topbar } from './components/Topbar'
import { mockAnalytics, mockHealth, mockKnowledge, mockTickets } from './mockData'
import type {
  Analytics,
  HealthStatus,
  KnowledgeArticle,
  KnowledgeArticleInput,
  Ticket,
  TicketCreateInput,
  TicketUpdateInput,
  ToastItem,
  View,
} from './types'
import { OPERATORS } from './utils/format'

function getInitialRoute(): { view: View; ticketId?: string } {
  const route = window.location.hash.replace(/^#\/?/, '')
  if (route === 'tickets/new' || route === 'new-ticket') return { view: 'new-ticket' }
  if (route.startsWith('tickets/')) {
    return { view: 'ticket', ticketId: route.split('/')[1] }
  }
  if (route === 'dashboard' || route === 'overview') return { view: 'overview' }
  if (route === 'knowledge') return { view: 'knowledge' }
  if (route === 'analytics') return { view: 'analytics' }
  if (route === 'inbox' || route === 'tickets') return { view: 'inbox' }
  return { view: 'overview' }
}

export default function App() {
  const initial = getInitialRoute()
  const [view, setView] = useState<View>(initial.view)
  const [ticketId, setTicketId] = useState<string>(initial.ticketId || 'TICK-1042')
  const [tickets, setTickets] = useState<Ticket[]>(mockTickets)
  const [analytics, setAnalytics] = useState<Analytics>(mockAnalytics)
  const [knowledge, setKnowledge] = useState<KnowledgeArticle[]>(mockKnowledge)
  const [health, setHealth] = useState<HealthStatus>(mockHealth)
  const [source, setSource] = useState<'api' | 'fallback'>('fallback')
  const [loading, setLoading] = useState(true)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [quickSearch, setQuickSearch] = useState('')
  const [operator, setOperator] = useState<string>(
    () => window.localStorage.getItem('resolveai_operator') || OPERATORS[0]
  )
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    const saved = window.localStorage.getItem('resolveai_theme')
    return saved === 'dark' ? 'dark' : 'light'
  })
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const refreshSequence = useRef(0)
  const hasLoadedLiveData = useRef(false)

  const pushToast = useCallback(
    (tone: ToastItem['tone'], message: string) => {
      const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`
      setToasts((prev) => [...prev, { id, tone, message }])
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((item) => item.id !== id))
      }, 3600)
    },
    []
  )

  const refreshData = useCallback(async () => {
    const sequence = ++refreshSequence.current
    const data = await loadPlatformData()
    if (sequence !== refreshSequence.current) return
    setSource(data.source)
    if (data.source === 'fallback' && hasLoadedLiveData.current) return
    hasLoadedLiveData.current = data.source === 'api'
    setTickets(data.tickets)
    setAnalytics(data.analytics)
    setKnowledge(data.knowledge)
    setHealth(data.health)
  }, [])

  useEffect(() => {
    refreshData().finally(() => setLoading(false))
  }, [refreshData])

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    window.localStorage.setItem('resolveai_theme', theme)
  }, [theme])

  useEffect(() => {
    window.localStorage.setItem('resolveai_operator', operator)
  }, [operator])

  useEffect(() => {
    const onHashChange = () => {
      const route = getInitialRoute()
      setView(route.view)
      if (route.ticketId) setTicketId(route.ticketId)
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  const navigate = useCallback(
    (next: View, id?: string) => {
      if (next === 'ticket') {
        const target = id || ticketId
        setTicketId(target)
        window.location.hash = `/tickets/${target}`
      } else if (next === 'new-ticket') {
        window.location.hash = '/tickets/new'
      } else {
        window.location.hash = `/${next}`
      }
      setView(next)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    },
    [ticketId]
  )

  const mergeTicket = useCallback((updated: Ticket) => {
    setTickets((current) => [
      updated,
      ...current.filter((item) => item.id !== updated.id),
    ])
  }, [])

  const selectedTicket = useMemo(
    () => tickets.find((item) => item.id === ticketId),
    [tickets, ticketId]
  )

  const openCount = useMemo(
    () => tickets.filter((t) => t.status !== 'Resolved').length,
    [tickets]
  )

  const escalatedCount = useMemo(
    () => tickets.filter((t) => t.status === 'Escalated').length,
    [tickets]
  )

  const attentionTickets = useMemo(
    () =>
      tickets.filter(
        (t) => t.status === 'Escalated' || t.status === 'In Review'
      ),
    [tickets]
  )

  const handleCreateTicket = async (payload: TicketCreateInput) => {
    const created = await createTicket(payload)
    mergeTicket(created)
    hasLoadedLiveData.current = true
    setSource('api')
    navigate('ticket', created.id)
    pushToast('success', created.engine_mode === 'Rules fallback'
        ? `${created.id} created with keyword rules because the AI model was unavailable`
        : `${created.id} created and analyzed`)
    void refreshData()
  }

  const handleUpdateTicket = async (id: string, payload: TicketUpdateInput) => {
    try {
      const updated = await updateTicket(id, payload)
      mergeTicket(updated)
      pushToast('success', `Updated ${id}`)
      void refreshData()
    } catch (e) {
      pushToast('error', e instanceof Error ? e.message : 'Update failed')
    }
  }

  const handleApproveTicket = async (id: string, finalResponse: string) => {
    try {
      const approved = await approveTicket(id, finalResponse, operator)
      mergeTicket(approved)
      pushToast('success', `${id} approved & resolved by ${operator}`)
      void refreshData()
    } catch (e) {
      pushToast('error', e instanceof Error ? e.message : 'Approval failed')
    }
  }

  const handleReanalyzeTicket = async (id: string) => {
    try {
      const analyzed = await reanalyzeTicket(id)
      mergeTicket(analyzed)
      pushToast('info', `Re-ran triage on ${id}`)
      void refreshData()
    } catch (e) {
      pushToast('error', e instanceof Error ? e.message : 'Triage failed')
    }
  }

  const handleAddNote = async (id: string, body: string) => {
    try {
      const updated = await addTicketNote(id, operator, body)
      mergeTicket(updated)
      pushToast('success', 'Internal note saved')
      void refreshData()
    } catch (e) {
      pushToast('error', e instanceof Error ? e.message : 'Failed to save note')
      throw e
    }
  }

  const handleCreateArticle = async (payload: KnowledgeArticleInput) => {
    try {
      const created = await createKnowledgeArticle(payload)
      setKnowledge((prev) => [...prev, created])
      pushToast('success', `Created policy ${created.id}`)
      void refreshData()
    } catch (e) {
      pushToast('error', e instanceof Error ? e.message : 'Failed to create policy')
      throw e
    }
  }

  const handleUpdateArticle = async (
    id: string,
    payload: Partial<KnowledgeArticleInput>
  ) => {
    try {
      const updated = await updateKnowledgeArticle(id, payload)
      setKnowledge((prev) => prev.map((a) => (a.id === id ? updated : a)))
      pushToast('success', `Updated policy ${id}`)
      void refreshData()
    } catch (e) {
      pushToast('error', e instanceof Error ? e.message : 'Failed to update policy')
      throw e
    }
  }

  const handleDeleteArticle = async (id: string) => {
    try {
      await deleteKnowledgeArticle(id)
      setKnowledge((prev) => prev.filter((a) => a.id !== id))
      pushToast('info', `Deleted policy ${id}`)
      void refreshData()
    } catch (e) {
      pushToast('error', e instanceof Error ? e.message : 'Failed to delete policy')
      throw e
    }
  }

  if (loading) {
    return (
      <div className="loading-viewport">
        <div className="loading-card">
          <span className="spinner-ring" />
          <strong>Loading ResolveAI Operations</strong>
          <small>Loading tickets…</small>
        </div>
      </div>
    )
  }

  return (
    <div className="workspace-shell">
      <Sidebar
        view={view}
        navigate={navigate}
        mobileOpen={mobileOpen}
        close={() => setMobileOpen(false)}
        openCount={openCount}
        escalatedCount={escalatedCount}
        operator={operator}
        onOperatorChange={setOperator}
        theme={theme}
        onToggleTheme={() =>
          setTheme((prev) => (prev === 'light' ? 'dark' : 'light'))
        }
        health={health}
        source={source}
      />

      <div className="workspace-main">
        <Topbar
          view={view}
          ticketId={selectedTicket?.id}
          quickSearch={quickSearch}
          onQuickSearch={setQuickSearch}
          onMenuOpen={() => setMobileOpen(true)}
          attentionTickets={attentionTickets}
          navigate={navigate}
        />

        <main className="workspace-content">
          {view === 'overview' && (
            <OverviewView
              tickets={tickets}
              analytics={analytics}
              health={health}
              source={source}
              navigate={navigate}
            />
          )}
          {view === 'inbox' && (
            <InboxView
              tickets={tickets}
              quickSearch={quickSearch}
              onQuickSearch={setQuickSearch}
              navigate={navigate}
            />
          )}
          {view === 'new-ticket' && (
            <NewTicketView
              navigate={navigate}
              onCreate={handleCreateTicket}
              liveAi={source === 'api' && health.mode === 'AI'}
            />
          )}
          {view === 'ticket' && selectedTicket && (
            <TicketDetailView
              key={selectedTicket.id}
              ticket={selectedTicket}
              operator={operator}
              knowledge={knowledge}
              navigate={navigate}
              onUpdate={handleUpdateTicket}
              onApprove={handleApproveTicket}
              onReanalyze={handleReanalyzeTicket}
              onAddNote={handleAddNote}
            />
          )}
          {view === 'ticket' && !selectedTicket && (
            <section className="panel">
              <h2>Ticket unavailable</h2>
              <p>{ticketId} is missing from the current ticket list.</p>
              <button className="btn btn-secondary" onClick={() => navigate('inbox')}>
                Back to inbox
              </button>
            </section>
          )}
          {view === 'knowledge' && (
            <KnowledgeBaseView
              knowledge={knowledge}
              onCreateArticle={handleCreateArticle}
              onUpdateArticle={handleUpdateArticle}
              onDeleteArticle={handleDeleteArticle}
            />
          )}
          {view === 'analytics' && <AnalyticsView analytics={analytics} />}
        </main>
      </div>

      <ToastStack
        toasts={toasts}
        onDismiss={(id) =>
          setToasts((prev) => prev.filter((item) => item.id !== id))
        }
      />
    </div>
  )
}
