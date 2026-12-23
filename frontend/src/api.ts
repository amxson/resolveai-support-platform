import { mockAnalytics, mockHealth, mockKnowledge, mockTickets } from './mockData'
import type {
  Analytics,
  HealthStatus,
  KnowledgeArticle,
  KnowledgeArticleInput,
  Ticket,
  TicketCreateInput,
  TicketUpdateInput,
} from './types'

const apiBase = (
  import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://localhost:8000' : '')
).replace(/\/$/, '')
const hostedDemo = import.meta.env.VITE_HOSTED_DEMO === 'true'
const sessionKey = 'resolveai_public_demo_v2'

async function demoRequest<T>(path: string, options?: RequestInit): Promise<T> {
  const send = async () => {
    const saved = localStorage.getItem(sessionKey)
    const method = options?.method || 'GET'
    const response = await fetch('/api/demo', {
      credentials: 'omit',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(60_000),
      body: JSON.stringify({
        state: saved ? JSON.parse(saved) : null,
        method,
        path,
        payload: options?.body ? JSON.parse(String(options.body)) : null,
      }),
    })
    if (!response.ok) throw new Error(await parseError(response))
    const envelope = (await response.json()) as { result: T; state: unknown }
    if (method !== 'GET') localStorage.setItem(sessionKey, JSON.stringify(envelope.state))
    return envelope.result
  }
  return navigator.locks ? navigator.locks.request(sessionKey, send) : send()
}

async function parseError(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: unknown }
    if (typeof payload.detail === 'string') return payload.detail
    if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      const first = payload.detail[0] as { msg?: string; loc?: unknown[] }
      if (first?.msg) return first.msg
    }
  } catch {
    // ignore JSON parse failure
  }
  return `Request failed with status ${response.status}`
}

async function request<T>(
  path: string,
  options?: RequestInit,
  timeoutMs = 5000
): Promise<T> {
  if (hostedDemo) return demoRequest<T>(path, options)
  if (!apiBase) throw new Error('API base URL is not configured.')
  const response = await fetch(`${apiBase}${path}`, {
    ...options,
    signal: AbortSignal.timeout(timeoutMs),
  })
  if (!response.ok) {
    throw new Error(await parseError(response))
  }
  if (response.status === 204) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

type PlatformData = {
  tickets: Ticket[]
  analytics: Analytics
  knowledge: KnowledgeArticle[]
  health: HealthStatus
  source: 'api' | 'fallback'
}

export async function loadPlatformData(): Promise<PlatformData> {
  try {
    if (hostedDemo) {
      const snapshot = await demoRequest<Omit<PlatformData, 'source'>>('/snapshot')
      return { ...snapshot, source: 'api' }
    }
    const [ticketData, analytics, knowledge, health] = await Promise.all([
      request<{ items: Ticket[] }>('/tickets'),
      request<Analytics>('/analytics'),
      request<KnowledgeArticle[]>('/knowledge-base'),
      request<HealthStatus>('/health'),
    ])
    return {
      tickets: ticketData.items,
      analytics,
      knowledge,
      health,
      source: 'api',
    }
  } catch {
    return {
      tickets: mockTickets,
      analytics: mockAnalytics,
      knowledge: mockKnowledge,
      health: mockHealth,
      source: 'fallback',
    }
  }
}

export async function createTicket(payload: TicketCreateInput): Promise<Ticket> {
  return request<Ticket>(
    '/tickets',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    60_000
  )
}

export async function updateTicket(
  ticketId: string,
  payload: TicketUpdateInput
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${ticketId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function approveTicket(
  ticketId: string,
  finalResponse: string,
  actor: string
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${ticketId}/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ final_response: finalResponse, actor }),
  })
}

export async function reanalyzeTicket(ticketId: string): Promise<Ticket> {
  return request<Ticket>(
    `/tickets/${ticketId}/analyze`,
    { method: 'POST' },
    60_000
  )
}

export async function addTicketNote(
  ticketId: string,
  author: string,
  body: string
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${ticketId}/notes`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ author, body }),
  })
}

export async function createKnowledgeArticle(
  payload: KnowledgeArticleInput
): Promise<KnowledgeArticle> {
  return request<KnowledgeArticle>('/knowledge-base', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function updateKnowledgeArticle(
  articleId: string,
  payload: Partial<KnowledgeArticleInput>
): Promise<KnowledgeArticle> {
  return request<KnowledgeArticle>(`/knowledge-base/${articleId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function deleteKnowledgeArticle(articleId: string): Promise<void> {
  return request<void>(`/knowledge-base/${articleId}`, {
    method: 'DELETE',
  })
}
