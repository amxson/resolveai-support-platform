import { AlertTriangle, BookOpen, CheckCircle2, Gauge } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Analytics } from '../types'
import { formatDuration } from '../utils/format'

const PRIORITY_COLORS: Record<string, string> = {
  Low: '#64748B',
  Medium: '#D97706',
  High: '#EA580C',
  Urgent: '#DC2626',
}

export function AnalyticsView({ analytics }: { analytics: Analytics }) {
  const priorityData = Object.entries(analytics.by_priority).map(([name, value]) => ({
    name,
    value,
  }))
  const categoryData = Object.entries(analytics.by_category).map(([name, value]) => ({
    name: name.replace(' Question', '').replace(' Issue', ''),
    value,
  }))
  const maxCategory = Math.max(1, ...categoryData.map((d) => d.value))

  return (
    <div className="page-stack">
      <section className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-top">
            <span>Resolution rate</span>
            <CheckCircle2 size={15} />
          </div>
          <strong className="kpi-value">{analytics.resolution_rate}%</strong>
          <small>
            {analytics.resolved_tickets} of {analytics.total_tickets} tickets resolved
          </small>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span>Escalation rate</span>
            <AlertTriangle size={15} />
          </div>
          <strong className="kpi-value">{analytics.escalation_rate}%</strong>
          <small>Flagged for specialist review</small>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span>Avg. confidence</span>
            <Gauge size={15} />
          </div>
          <strong className="kpi-value">{analytics.average_confidence}%</strong>
          <small>Across all triaged tickets</small>
        </div>

        <div className="kpi-card">
          <div className="kpi-top">
            <span>Policy coverage</span>
            <BookOpen size={15} />
          </div>
          <strong className="kpi-value">{analytics.policy_coverage_rate}%</strong>
          <small>Grounded in live KB articles</small>
        </div>
      </section>

      <section className="analytics-top-grid">
        <div className="card panel-pad">
          <div className="card-head">
            <div>
              <h2>Weekly intake &amp; resolution</h2>
              <p>Persisted ticket volume across the trailing 7 days</p>
            </div>
            <span className="meta-pill">{analytics.engine_mode}</span>
          </div>
          <div className="chart-box tall">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={analytics.weekly_volume}
                barGap={4}
                margin={{ top: 10, right: 8, left: -24, bottom: 0 }}
              >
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
                  cursor={{ fill: 'var(--bg-subtle)' }}
                  contentStyle={{
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Bar
                  isAnimationActive={false}
                  dataKey="tickets"
                  name="Received"
                  fill="#94A3B8"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  isAnimationActive={false}
                  dataKey="resolved"
                  name="Resolved"
                  fill="#2563EB"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card panel-pad">
          <div className="card-head">
            <div>
              <h2>Priority breakdown</h2>
              <p>Queue distribution by urgency</p>
            </div>
          </div>
          <div className="donut-stage">
            <ResponsiveContainer width="100%" height={190}>
              <PieChart>
                <Pie
                  isAnimationActive={false}
                  data={priorityData}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={56}
                  outerRadius={78}
                  paddingAngle={3}
                  stroke="none"
                >
                  {priorityData.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={PRIORITY_COLORS[entry.name] || '#64748B'}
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
              <span>total</span>
            </div>
          </div>
          <div className="legend-grid">
            {priorityData.map((item) => (
              <div key={item.name} className="legend-item">
                <span>
                  <i style={{ background: PRIORITY_COLORS[item.name] || '#64748B' }} />
                  {item.name}
                </span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="analytics-bottom-grid">
        <div className="card panel-pad">
          <div className="card-head">
            <div>
              <h2>Tickets by category</h2>
              <p>Classification volume across active categories</p>
            </div>
          </div>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={categoryData}
                layout="vertical"
                margin={{ top: 4, right: 20, left: 6, bottom: 4 }}
              >
                <XAxis type="number" hide domain={[0, maxCategory + 1]} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={95}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
                />
                <Tooltip
                  cursor={{ fill: 'var(--bg-subtle)' }}
                  contentStyle={{
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Bar
                  isAnimationActive={false}
                  dataKey="value"
                  name="Tickets"
                  fill="#2563EB"
                  barSize={14}
                  radius={[0, 4, 4, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card panel-pad">
          <div className="card-head">
            <div>
              <h2>5-stage pipeline telemetry</h2>
              <p>Live aggregated confidence &amp; measured execution latency</p>
            </div>
          </div>
          <div className="stage-table">
            <div className="stage-table-head">
              <span>Stage</span>
              <span>Runs</span>
              <span>Avg. Conf</span>
              <span>Avg. Latency</span>
            </div>
            {analytics.stage_metrics.map((metric) => (
              <div key={metric.stage} className="stage-table-row">
                <strong>{metric.stage}</strong>
                <span className="mono-num">{metric.runs}</span>
                <span className="mono-num">{metric.avg_confidence}%</span>
                <span className="mono-num">{formatDuration(metric.avg_duration_ms)}</span>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  )
}
