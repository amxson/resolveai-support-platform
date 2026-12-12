import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Database,
  Gauge,
  Inbox,
  Shield,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Analytics, HealthStatus, Ticket, View } from '../types'
import { TicketTable } from './TicketTable'

const CATEGORY_COLORS = ['#4F46E5', '#2563EB', '#0D9488', '#D97706', '#DC2626', '#64748B']

interface OverviewViewProps {
  tickets: Ticket[]
  analytics: Analytics
  health: HealthStatus
  source: 'api' | 'fallback'
  navigate: (view: View, ticketId?: string) => void
}

export function OverviewView({
  tickets,
  analytics,
  health,
  source,
  navigate,
}: OverviewViewProps) {
  const categoryData = Object.entries(analytics.by_category).map(([name, value]) => ({
    name,
    value,
  }))

  const priorityQueue = tickets
    .filter((t) => t.status !== 'Resolved')
    .slice(0, 5)
  const displayRows = priorityQueue.length ? priorityQueue : tickets.slice(0, 5)

  return (
    <div className="page-stack">
      <section className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-top">
            <span>Open queue</span>
            <Inbox size={15} />
          </div>
          <strong className="kpi-value">{analytics.open_tickets}</strong>
          <small>
            {analytics.total_tickets} total persisted tickets
          </small>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span>Urgent &amp; high</span>
            <AlertTriangle size={15} />
          </div>
          <strong className="kpi-value">{analytics.urgent_tickets}</strong>
          <small>{analytics.escalation_rate}% flagged for specialist sign-off</small>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span>Resolution rate</span>
            <CheckCircle2 size={15} />
          </div>
          <strong className="kpi-value">{analytics.resolution_rate}%</strong>
          <small>
            {analytics.resolved_tickets} resolved · {analytics.approved_tickets} approved
          </small>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span>Avg. confidence</span>
            <Gauge size={15} />
          </div>
          <strong className="kpi-value">{analytics.average_confidence}%</strong>
          <small>{analytics.policy_coverage_rate}% matched to policy KB</small>
        </div>
      </section>

      <section className="overview-charts">
        <div className="card panel-pad">
          <div className="card-head">
            <div>
              <h2>7-day ticket volume</h2>
              <p>Received vs. resolved counts grouped by UTC creation day</p>
            </div>
            <span className="meta-pill">Last 7 days</span>
          </div>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={analytics.weekly_volume}
                margin={{ top: 10, right: 8, left: -24, bottom: 0 }}
              >
                <defs>
                  <linearGradient id="volFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#2563EB" stopOpacity={0.18} />
                    <stop offset="100%" stopColor="#2563EB" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="var(--border-subtle)" vertical={false} />
                <XAxis
                  dataKey="day"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
                />
                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
                />
                <Tooltip
                  contentStyle={{
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Area
                  isAnimationActive={false}
                  type="monotone"
                  dataKey="tickets"
                  name="Received"
                  stroke="#2563EB"
                  strokeWidth={2}
                  fill="url(#volFill)"
                />
                <Area
                  isAnimationActive={false}
                  type="monotone"
                  dataKey="resolved"
                  name="Resolved"
                  stroke="#15803D"
                  strokeWidth={1.75}
                  strokeDasharray="4 4"
                  fill="transparent"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card panel-pad">
          <div className="card-head">
            <div>
              <h2>Issue distribution</h2>
              <p>Tickets grouped by triaged category</p>
            </div>
          </div>
          <div className="donut-stage">
            <ResponsiveContainer width="100%" height={190}>
              <PieChart>
                <Pie
                  isAnimationActive={false}
                  data={categoryData}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={52}
                  outerRadius={74}
                  paddingAngle={3}
                  stroke="none"
                >
                  {categoryData.map((entry, idx) => (
                    <Cell
                      key={entry.name}
                      fill={CATEGORY_COLORS[idx % CATEGORY_COLORS.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="donut-center-label">
              <strong>{analytics.total_tickets}</strong>
              <span>tickets</span>
            </div>
          </div>
          <div className="legend-grid">
            {categoryData.slice(0, 6).map((item, idx) => (
              <div key={item.name} className="legend-item">
                <span>
                  <i
                    style={{
                      background: CATEGORY_COLORS[idx % CATEGORY_COLORS.length],
                    }}
                  />
                  {item.name}
                </span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="overview-lower">
        <div className="card table-card">
          <div className="card-head table-head-pad">
            <div>
              <h2>Priority queue</h2>
              <p>Open items requiring review or escalation sign-off</p>
            </div>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => navigate('inbox')}
            >
              <span>Open inbox</span>
              <ArrowRight size={14} />
            </button>
          </div>
          <TicketTable tickets={displayRows} navigate={navigate} compact />
        </div>

        <div className="card panel-pad runtime-card">
          <div className="card-head">
            <div>
              <h2>Runtime &amp; guardrails</h2>
              <p>Live backend operational limits</p>
            </div>
            <span className={`status-badge ${source === 'api' ? 'ok' : 'warn'}`}>
              {source === 'api' ? 'Healthy' : 'Fallback'}
            </span>
          </div>

          <dl className="runtime-specs">
            <div>
              <dt>
                <Shield size={14} /> Engine mode
              </dt>
              <dd>{analytics.engine_mode}</dd>
            </div>
            <div>
              <dt>
                <Database size={14} /> Persistence
              </dt>
              <dd>
                {health.storage === 'sqlite' ? 'SQLite (WAL)' : health.storage}
              </dd>
            </div>
            <div>
              <dt>Capacity</dt>
              <dd>
                {health.ticket_count} / {health.max_tickets} tickets
              </dd>
            </div>
            <div>
              <dt>Write rate limit</dt>
              <dd>{health.writes_per_minute} req / min</dd>
            </div>
            <div>
              <dt>Concurrency guard</dt>
              <dd>{health.max_concurrency} parallel slots</dd>
            </div>
            <div>
              <dt>Knowledge articles</dt>
              <dd>{health.knowledge_articles} indexed</dd>
            </div>
          </dl>
        </div>
      </section>
    </div>
  )
}
