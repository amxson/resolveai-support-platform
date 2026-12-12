import { useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, ArrowLeft, CheckCircle2, LoaderCircle, Send } from 'lucide-react'
import type { TicketCreateInput, View } from '../types'

interface NewTicketViewProps {
  navigate: (view: View, ticketId?: string) => void
  onCreate: (payload: TicketCreateInput) => Promise<void>
}

const PRESETS: { label: string; data: TicketCreateInput }[] = [
  {
    label: 'Stalled international shipment',
    data: {
      customer_name: 'Jordan Lee',
      customer_email: 'jordan.lee@example.com',
      subject: 'Delayed order and refund request',
      message:
        'My order has been delayed for 6 days and tracking has stopped updating. I need a refund or a clear carrier update.',
      channel: 'Web Form',
      reference_id: 'ORD-48291',
    },
  },
  {
    label: 'Duplicate card charge',
    data: {
      customer_name: 'Priya Nair',
      customer_email: 'priya.nair@acme.io',
      subject: 'Checkout crashed with two pending charges',
      message:
        'Checkout threw a 500 error right after card submission, and my statement now shows two pending charges.',
      channel: 'Email',
      reference_id: 'PAY-90312',
    },
  },
  {
    label: 'Account reset lockout',
    data: {
      customer_name: 'Marcus Vance',
      customer_email: 'mvance@northstar.co',
      subject: 'Locked out — password reset email never arrives',
      message:
        'I requested a password reset four times today and checked spam, but no email arrived. Locked out before a client call.',
      channel: 'Chat',
      reference_id: 'ACC-22091',
    },
  },
]

const PIPELINE_STAGES = [
  { step: '01', name: 'Triage Agent', detail: 'Classify category, priority, and sentiment' },
  { step: '02', name: 'Knowledge Base Agent', detail: 'Lexical scoring across live policy index' },
  { step: '03', name: 'Response Writer Agent', detail: 'Draft context-grounded customer reply' },
  { step: '04', name: 'Quality Review Agent', detail: 'Verify tone and block unsupported promises' },
  { step: '05', name: 'Decision Agent', detail: 'Compute escalation & operator next action' },
]

export function NewTicketView({ navigate, onCreate }: NewTicketViewProps) {
  const [form, setForm] = useState<TicketCreateInput>({
    customer_name: '',
    customer_email: '',
    subject: '',
    message: '',
    channel: 'Email',
    reference_id: '',
  })
  const [submitting, setSubmitting] = useState(false)
  const [activeStage, setActiveStage] = useState(-1)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!submitting) {
      setActiveStage(-1)
      return
    }
    setActiveStage(0)
    const timer = window.setInterval(() => {
      setActiveStage((prev) => (prev < 4 ? prev + 1 : prev))
    }, 240)
    return () => window.clearInterval(timer)
  }, [submitting])

  const updateField = (field: keyof TicketCreateInput, value: string) =>
    setForm((current) => ({ ...current, [field]: value }))

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      await onCreate({
        ...form,
        reference_id: form.reference_id?.trim() || undefined,
      })
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : 'Unable to process ticket. Check backend connection and retry.'
      )
      setSubmitting(false)
    }
  }

  return (
    <div className="page-stack">
      <div className="detail-action-bar">
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => navigate('inbox')}
        >
          <ArrowLeft size={14} />
          <span>Back to inbox</span>
        </button>

        <div className="preset-row">
          <span className="preset-label">Quick fill:</span>
          {PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              className="btn btn-secondary btn-xs"
              onClick={() => setForm(preset.data)}
            >
              {preset.label}
            </button>
          ))}
        </div>
      </div>

      <div className="intake-grid">
        <form className="card panel-pad intake-card" onSubmit={handleSubmit}>
          <div className="card-head">
            <div>
              <h2>Submit support ticket</h2>
              <p>{import.meta.env.VITE_HOSTED_DEMO === 'true' ? 'Use sample data. Tickets are saved in this browser.' : 'Runs the five-stage triage and policy pipeline.'}</p>
            </div>
            <span className="meta-pill">Required *</span>
          </div>

          <div className="form-fields-grid">
            <label className="form-field">
              <span>Customer name *</span>
              <input
                required
                minLength={2}
                maxLength={100}
                value={form.customer_name}
                onChange={(e) => updateField('customer_name', e.target.value)}
                placeholder="Jordan Lee"
              />
            </label>

            <label className="form-field">
              <span>Customer email *</span>
              <input
                required
                type="email"
                value={form.customer_email}
                onChange={(e) => updateField('customer_email', e.target.value)}
                placeholder="jordan.lee@example.com"
              />
            </label>

            <label className="form-field span-2">
              <span>Subject *</span>
              <input
                required
                minLength={4}
                maxLength={140}
                value={form.subject}
                onChange={(e) => updateField('subject', e.target.value)}
                placeholder="Concise summary of the customer issue"
              />
            </label>

            <label className="form-field span-2">
              <span className="label-row">
                <span>Customer message *</span>
                <small>{form.message.length} / 5000</small>
              </span>
              <textarea
                required
                minLength={10}
                maxLength={5000}
                rows={7}
                value={form.message}
                onChange={(e) => updateField('message', e.target.value)}
                placeholder="Paste the customer email, chat transcript, or web form report…"
              />
            </label>

            <label className="form-field">
              <span>Channel</span>
              <select
                value={form.channel}
                onChange={(e) => updateField('channel', e.target.value)}
              >
                <option value="Email">Email</option>
                <option value="Chat">Chat</option>
                <option value="Web Form">Web Form</option>
              </select>
            </label>

            <label className="form-field">
              <span>Order / account reference</span>
              <input
                maxLength={80}
                value={form.reference_id || ''}
                onChange={(e) => updateField('reference_id', e.target.value)}
                placeholder="Optional (e.g. ORD-48291)"
              />
            </label>
          </div>

          {error && (
            <div className="alert-error" role="alert">
              <AlertCircle size={15} />
              <span>{error}</span>
            </div>
          )}

          <div className="form-footer">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => navigate('inbox')}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
            >
              {submitting ? (
                <LoaderCircle size={15} className="spin" />
              ) : (
                <Send size={14} />
              )}
              <span>{submitting ? 'Running 5-stage pipeline…' : 'Create & Analyze Ticket'}</span>
            </button>
          </div>
        </form>

        <aside className="card panel-pad pipeline-aside">
          <div className="card-head">
            <div>
              <h3>Execution pipeline</h3>
              <p>Sequential stage verification</p>
            </div>
            <span className="meta-pill">5 stages</span>
          </div>

          <div className="pipeline-steps">
            {PIPELINE_STAGES.map((stage, idx) => {
              const done = submitting && idx < activeStage
              const current = submitting && idx === activeStage
              return (
                <div
                  key={stage.step}
                  className={`pipeline-step-row ${done ? 'done' : ''} ${
                    current ? 'current' : ''
                  }`}
                >
                  <span className="step-num">{stage.step}</span>
                  <div>
                    <strong>{stage.name}</strong>
                    <small>{stage.detail}</small>
                  </div>
                  {current ? (
                    <LoaderCircle size={15} className="spin" />
                  ) : (
                    <CheckCircle2 size={15} />
                  )}
                </div>
              )
            })}
          </div>

          <div className="pipeline-note">
            The pipeline checks the knowledge base for relevant policies and queues a reply for review.
          </div>
        </aside>
      </div>
    </div>
  )
}
