export type View = 'inbox' | 'overview' | 'new-ticket' | 'ticket' | 'knowledge' | 'analytics'

export interface TicketCreateInput {
  customer_name: string
  customer_email: string
  subject: string
  message: string
  channel: 'Email' | 'Chat' | 'Web Form'
  reference_id?: string
}

export interface TicketUpdateInput {
  status?: string
  priority?: string
  assignee?: string
  final_response?: string
  escalation_needed?: boolean
  actor?: string
}

export interface AgentStep {
  name: string
  role: string
  status: string
  summary: string
  confidence: number | null
  duration_ms: number
}

export interface Customer {
  name: string
  email: string
  plan: string
  initials: string
}

export interface KnowledgeMatch {
  article_id: string
  title: string
  excerpt: string
  score: number | null
  section: string
}

export interface QualityReview {
  status: string
  score: number
  checks: string[]
  notes: string
}

export interface TicketNote {
  id: string
  author: string
  body: string
  created_at: string
}

export interface TicketEvent {
  id: string
  event_type: string
  actor: string
  detail: string
  created_at: string
}

export interface Ticket {
  id: string
  subject: string
  message: string
  customer: Customer
  channel: string
  reference_id?: string | null
  created_at: string
  updated_at: string
  category: string
  priority: string
  sentiment: string
  status: string
  confidence: number | null
  escalation_needed: boolean
  suggested_next_action: string
  reasoning_summary: string
  knowledge_match: KnowledgeMatch | null
  draft_response: string
  final_response: string
  quality_review: QualityReview | null
  agent_steps: AgentStep[]
  tags: string[]
  assignee?: string | null
  approved_at?: string | null
  approved_by?: string | null
  engine_mode?: string
  notes: TicketNote[]
  events: TicketEvent[]
  customer_ticket_count: number
}

export interface StageMetric {
  stage: string
  avg_confidence: number | null
  avg_duration_ms: number
  runs: number
}

export interface Analytics {
  total_tickets: number
  open_tickets: number
  urgent_tickets: number
  resolved_tickets: number
  approved_tickets: number
  average_confidence: number | null
  resolution_rate: number
  escalation_rate: number
  policy_coverage_rate: number
  average_first_response_minutes: number
  engine_mode: string
  by_status: Record<string, number>
  by_priority: Record<string, number>
  by_category: Record<string, number>
  weekly_volume: { day: string; tickets: number; resolved: number }[]
  stage_metrics: StageMetric[]
}

export interface KnowledgeArticle {
  id: string
  title: string
  category: string
  summary: string
  content: string
  updated_at: string
  usage_count: number
}

export interface KnowledgeArticleInput {
  title: string
  category: string
  summary: string
  content: string
}

export interface HealthStatus {
  status: string
  mode: string
  version: string
  ai_provider_configured: boolean
  message: string
  storage: string
  ticket_count: number
  max_tickets: number
  writes_per_minute: number
  max_concurrency: number
  knowledge_articles: number
}

export interface ToastItem {
  id: string
  tone: 'success' | 'error' | 'info'
  message: string
}
