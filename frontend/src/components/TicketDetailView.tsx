import { useEffect, useState, type FormEvent } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Check,
  CheckCircle2,
  Copy,
  MessageSquarePlus,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldCheck,
  X,
} from 'lucide-react'
import type { KnowledgeArticle, Ticket, TicketUpdateInput, View } from '../types'
import { OPERATORS, formatDateTime, formatDuration, formatRelativeTime } from '../utils/format'

interface TicketDetailViewProps {
  ticket: Ticket
  operator: string
  knowledge: KnowledgeArticle[]
  navigate: (view: View, ticketId?: string) => void
  onUpdate: (ticketId: string, payload: TicketUpdateInput) => Promise<void>
  onApprove: (ticketId: string, finalResponse: string) => Promise<void>
  onReanalyze: (ticketId: string) => Promise<void>
  onAddNote: (ticketId: string, body: string) => Promise<void>
}

export function TicketDetailView({
  ticket,
  operator,
  knowledge,
  navigate,
  onUpdate,
  onApprove,
  onReanalyze,
  onAddNote,
}: TicketDetailViewProps) {
  const [draftText, setDraftText] = useState(ticket.final_response)
  const [composerTab, setComposerTab] = useState<'edit' | 'diff'>('edit')
  const [noteBody, setNoteBody] = useState('')
  const [busy, setBusy] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [policyModalOpen, setPolicyModalOpen] = useState(false)

  useEffect(() => {
    setDraftText(ticket.final_response)
  }, [ticket.id, ticket.final_response])

  const matchedArticle = ticket.knowledge_match
    ? knowledge.find((a) => a.id === ticket.knowledge_match?.article_id) || null
    : null

  const totalPipelineMs = ticket.agent_steps.reduce(
    (sum, step) => sum + step.duration_ms,
    0
  )

  const isDirty = draftText.trim() !== ticket.final_response.trim()
  const isAlreadyApproved =
    ticket.status === 'Resolved' && Boolean(ticket.approved_by) && !isDirty

  const runAction = async (key: string, fn: () => Promise<void>) => {
    setBusy(key)
    try {
      await fn()
    } finally {
      setBusy(null)
    }
  }

  const handleCopy = async () => {
    await navigator.clipboard?.writeText(draftText)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1800)
  }

  const handleNoteSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (noteBody.trim().length < 2) return
    const submitted = noteBody
    try {
      await runAction('note', async () => {
        await onAddNote(ticket.id, submitted.trim())
        setNoteBody((current) => (current === submitted ? '' : current))
      })
    } catch {
      // The parent shows the error. Keep the draft so the operator can retry.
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

        <div className="detail-controls">
          <label className="control-field">
            <span>Status</span>
            <select
              value={ticket.status}
              disabled={busy !== null}
              onChange={(e) =>
                void runAction('meta', () =>
                  onUpdate(ticket.id, { status: e.target.value, actor: operator })
                )
              }
            >
              <option value="New">New</option>
              <option value="In Review">In Review</option>
              <option value="Escalated">Escalated</option>
              <option value="Resolved">Resolved</option>
            </select>
          </label>

          <label className="control-field">
            <span>Priority</span>
            <select
              value={ticket.priority}
              disabled={busy !== null}
              onChange={(e) =>
                void runAction('meta', () =>
                  onUpdate(ticket.id, { priority: e.target.value, actor: operator })
                )
              }
            >
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
              <option value="Urgent">Urgent</option>
            </select>
          </label>

          <label className="control-field">
            <span>Assignee</span>
            <select
              value={ticket.assignee || ''}
              disabled={busy !== null}
              onChange={(e) =>
                void runAction('meta', () =>
                  onUpdate(ticket.id, { assignee: e.target.value, actor: operator })
                )
              }
            >
              <option value="">Unassigned</option>
              {OPERATORS.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>

          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={busy !== null}
            onClick={() => void runAction('reanalyze', () => onReanalyze(ticket.id))}
          >
            <RefreshCw size={14} className={busy === 'reanalyze' ? 'spin' : ''} />
            <span>{busy === 'reanalyze' ? 'Running…' : 'Re-run pipeline'}</span>
          </button>

          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={busy !== null || isAlreadyApproved || !draftText.trim()}
            onClick={() =>
              void runAction('approve', () => onApprove(ticket.id, draftText))
            }
          >
            <CheckCircle2 size={14} />
            <span>
              {busy === 'approve'
                ? 'Approving…'
                : isAlreadyApproved
                  ? `Approved (${ticket.approved_by})`
                  : 'Approve & Resolve'}
            </span>
          </button>
        </div>
      </div>

      <section className="card ticket-banner">
        <div className="ticket-banner-main">
          <div className="ticket-meta-line">
            <span className="mono-id">{ticket.id}</span>
            <span>·</span>
            <span>{ticket.channel}</span>
            {ticket.reference_id && (
              <>
                <span>·</span>
                <span className="mono-id">{ticket.reference_id}</span>
              </>
            )}
            <span>·</span>
            <span>Created {formatRelativeTime(ticket.created_at)}</span>
            {ticket.approved_by && ticket.approved_at && (
              <>
                <span>·</span>
                <span className="approved-tag">
                  <ShieldCheck size={13} /> Approved by {ticket.approved_by}
                </span>
              </>
            )}
          </div>
          <h2>{ticket.subject}</h2>
        </div>

        <div className="ticket-banner-right">
          <span
            className={`badge badge-status-${ticket.status
              .toLowerCase()
              .replace(/\s+/g, '-')}`}
          >
            {ticket.status}
          </span>
          <span className={`badge badge-priority-${ticket.priority.toLowerCase()}`}>
            <i />
            {ticket.priority}
          </span>
          <div className="confidence-box">
            <strong>{ticket.confidence}%</strong>
            <span>confidence</span>
          </div>
        </div>
      </section>

      <div className="detail-grid">
        <main className="detail-main-col">
          <section className="card panel-pad">
            <div className="card-head">
              <div className="customer-header">
                <span className="mini-avatar lg">{ticket.customer.initials}</span>
                <div>
                  <h3>{ticket.customer.name}</h3>
                  <p>
                    {ticket.customer.email} · {ticket.customer.plan} plan ·{' '}
                    {ticket.customer_ticket_count}{' '}
                    {ticket.customer_ticket_count === 1 ? 'ticket' : 'tickets'}
                  </p>
                </div>
              </div>
              <time className="muted-time">{formatDateTime(ticket.created_at)}</time>
            </div>
            <div className="customer-message-body">{ticket.message}</div>
          </section>

          <section className="card panel-pad">
            <div className="card-head composer-head">
              <div>
                <h3>Customer reply &amp; quality gate</h3>
                <p>Edit the reviewed draft before approving resolution</p>
              </div>
              <div className="segmented">
                <button
                  type="button"
                  className={composerTab === 'edit' ? 'active' : ''}
                  onClick={() => setComposerTab('edit')}
                >
                  Reviewed reply
                </button>
                <button
                  type="button"
                  className={composerTab === 'diff' ? 'active' : ''}
                  onClick={() => setComposerTab('diff')}
                >
                  Stage 3 vs. Stage 4
                </button>
              </div>
            </div>

            {composerTab === 'edit' ? (
              <div className="composer-body">
                <textarea
                  className="reply-editor"
                  rows={8}
                  value={draftText}
                  onChange={(e) => setDraftText(e.target.value)}
                  aria-label="Customer reply draft"
                />
                <div className="composer-actions">
                  <div className="composer-left-btns">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => void handleCopy()}
                    >
                      {copied ? <Check size={14} /> : <Copy size={14} />}
                      <span>{copied ? 'Copied' : 'Copy'}</span>
                    </button>
                    {draftText !== ticket.draft_response && ticket.draft_response && (
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setDraftText(ticket.draft_response)}
                      >
                        <RotateCcw size={13} />
                        <span>Revert to Stage 3 draft</span>
                      </button>
                    )}
                  </div>
                  <div className="composer-right-btns">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={!isDirty || busy !== null}
                      onClick={() =>
                        void runAction('save', () =>
                          onUpdate(ticket.id, {
                            final_response: draftText,
                            actor: operator,
                          })
                        )
                      }
                    >
                      <Save size={14} />
                      <span>{busy === 'save' ? 'Saving…' : 'Save draft'}</span>
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="diff-compare">
                <div className="diff-pane">
                  <span className="diff-label">Stage 3 · Response Writer Draft</span>
                  <pre>{ticket.draft_response || 'No raw draft captured.'}</pre>
                </div>
                <div className="diff-pane">
                  <span className="diff-label">Stage 4 · Quality-Reviewed Output</span>
                  <pre>{draftText || 'No reviewed output.'}</pre>
                </div>
              </div>
            )}

            {ticket.quality_review && (
              <div className="qa-strip">
                <div className="qa-score-pill">
                  <ShieldCheck size={15} />
                  <span>
                    <strong>{ticket.quality_review.score}/100</strong>{' '}
                    {ticket.quality_review.status}
                  </span>
                </div>
                <div className="qa-check-list">
                  {ticket.quality_review.checks.map((check) => (
                    <span key={check}>
                      <Check size={12} /> {check}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </section>

          <section className="card panel-pad">
            <div className="card-head">
              <div>
                <h3>Internal notes &amp; audit trail</h3>
                <p>Operator collaboration notes and persisted state transitions</p>
              </div>
              <span className="meta-pill">{ticket.notes.length} notes</span>
            </div>

            <form className="note-form" onSubmit={handleNoteSubmit}>
              <input
                type="text"
                value={noteBody}
                onChange={(e) => setNoteBody(e.target.value)}
                placeholder={`Add an internal note as ${operator}…`}
                aria-label="Internal operator note"
                minLength={2}
                maxLength={2000}
              />
              <button
                type="submit"
                className="btn btn-secondary btn-sm"
                disabled={busy !== null || noteBody.trim().length < 2}
              >
                <MessageSquarePlus size={14} />
                <span>{busy === 'note' ? 'Adding…' : 'Add note'}</span>
              </button>
            </form>

            {ticket.notes.length > 0 && (
              <div className="notes-list">
                {ticket.notes.map((note) => (
                  <div key={note.id} className="note-item">
                    <div className="note-head">
                      <strong>{note.author}</strong>
                      <time>{formatDateTime(note.created_at)}</time>
                    </div>
                    <p>{note.body}</p>
                  </div>
                ))}
              </div>
            )}

            <div className="audit-list">
              <h4>Audit events</h4>
              {ticket.events.length === 0 ? (
                <p className="muted-empty">No events recorded yet.</p>
              ) : (
                <ul>
                  {[...ticket.events].reverse().map((evt) => (
                    <li key={evt.id}>
                      <span className="audit-dot" />
                      <div className="audit-copy">
                        <strong>{evt.detail}</strong>
                        <small>
                          {evt.actor} · {formatDateTime(evt.created_at)}
                        </small>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>
        </main>

        <aside className="detail-rail-col">
          <section className="card panel-pad">
            <div className="card-head">
              <h3>Triage summary</h3>
              <span className="meta-pill">{ticket.engine_mode || 'Deterministic'}</span>
            </div>

            <dl className="inspector-facts">
              <div>
                <dt>Category</dt>
                <dd>{ticket.category}</dd>
              </div>
              <div>
                <dt>Sentiment</dt>
                <dd>{ticket.sentiment}</dd>
              </div>
              <div>
                <dt>Routing</dt>
                <dd>{ticket.escalation_needed ? 'Specialist escalation' : 'Standard queue'}</dd>
              </div>
            </dl>

            <div className="rationale-box">
              <span>Reasoning</span>
              <p>{ticket.reasoning_summary}</p>
            </div>

            <div className="next-action-box">
              <span>Suggested next action</span>
              <p>{ticket.suggested_next_action}</p>
              <button
                type="button"
                className={`btn btn-sm btn-full ${
                  ticket.escalation_needed ? 'btn-secondary' : 'btn-outline-warn'
                }`}
                disabled={busy !== null}
                onClick={() =>
                  void runAction('meta', () =>
                    onUpdate(ticket.id, {
                      escalation_needed: !ticket.escalation_needed,
                      status: !ticket.escalation_needed ? 'Escalated' : 'In Review',
                      actor: operator,
                    })
                  )
                }
              >
                <AlertTriangle size={13} />
                <span>
                  {ticket.escalation_needed ? 'Clear escalation flag' : 'Escalate to specialist'}
                </span>
              </button>
            </div>
          </section>

          {ticket.knowledge_match && (
            <section className="card panel-pad">
              <div className="card-head">
                <h3>Policy citation</h3>
                <span className="match-badge">{ticket.knowledge_match.score}% match</span>
              </div>
              <div className="citation-card">
                <div className="citation-id">
                  <BookOpen size={13} />
                  <span>
                    {ticket.knowledge_match.article_id} · {ticket.knowledge_match.section}
                  </span>
                </div>
                <strong>{ticket.knowledge_match.title}</strong>
                <blockquote>“{ticket.knowledge_match.excerpt}”</blockquote>
                <div className="citation-actions">
                  {matchedArticle ? (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm btn-full"
                      onClick={() => setPolicyModalOpen(true)}
                    >
                      Inspect full policy
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm btn-full"
                      onClick={() => navigate('knowledge')}
                    >
                      Open Knowledge Base
                    </button>
                  )}
                </div>
              </div>
            </section>
          )}

          <section className="card panel-pad">
            <div className="card-head">
              <h3>5-stage execution trace</h3>
              <span className="mono-num">{formatDuration(totalPipelineMs)}</span>
            </div>
            <div className="trace-list">
              {ticket.agent_steps.map((step, index) => (
                <div key={step.name} className="trace-step">
                  <div className="trace-index">{index + 1}</div>
                  <div className="trace-body">
                    <div className="trace-top">
                      <strong>{step.name}</strong>
                      <span className="mono-num">{formatDuration(step.duration_ms)}</span>
                    </div>
                    <small className="trace-role">{step.role}</small>
                    <p>{step.summary}</p>
                    <span className="trace-conf">{step.confidence}% confidence</span>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </aside>
      </div>

      {policyModalOpen && matchedArticle && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={matchedArticle.title}
        >
          <div className="modal-card">
            <div className="modal-head">
              <div>
                <span className="mono-id">
                  {matchedArticle.id} · {matchedArticle.category}
                </span>
                <h3>{matchedArticle.title}</h3>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setPolicyModalOpen(false)}
                aria-label="Close policy preview"
              >
                <X size={16} />
              </button>
            </div>
            <p className="modal-summary">{matchedArticle.summary}</p>
            <div className="modal-content-box">{matchedArticle.content}</div>
            <div className="modal-foot">
              <small>
                Updated {matchedArticle.updated_at} · Used {matchedArticle.usage_count}×
              </small>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setPolicyModalOpen(false)
                  navigate('knowledge')
                }}
              >
                Manage in Knowledge Base
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
