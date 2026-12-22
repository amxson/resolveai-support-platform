import demoTickets from './demoTickets.json'
import type { Analytics, KnowledgeArticle, Ticket } from './types'

// Written by backend/scripts/export_demo.py from the rules pipeline.
export const mockTickets: Ticket[] = demoTickets

export const mockKnowledge: KnowledgeArticle[] = [
  { id: 'KB-001', title: 'Delivery delays and carrier escalation', category: 'Delivery Issue', summary: 'Steps for delayed shipments, stalled tracking, and carrier checks.', content: 'When tracking has not updated for more than three business days, offer a carrier check. Escalate orders more than five business days late.', updated_at: 'Jul 12, 2026', usage_count: 84 },
  { id: 'KB-002', title: 'Refund eligibility and payment routing', category: 'Refund Request', summary: 'Eligibility rules for unopened items and original payment refunds.', content: 'Unopened items can usually be refunded within 30 days. Confirm the order number and route approved refunds to the original method.', updated_at: 'Jul 10, 2026', usage_count: 61 },
  { id: 'KB-003', title: 'Account recovery and reset troubleshooting', category: 'Account Access', summary: 'Safe reset steps and escalation triggers for locked accounts.', content: 'Ask the customer to check spam, wait ten minutes, and retry with the account email. Escalate when reset emails never arrive.', updated_at: 'Jul 8, 2026', usage_count: 73 },
  { id: 'KB-004', title: 'Duplicate charges and checkout errors', category: 'Technical Bug', summary: 'Billing-safe response guidance for checkout and duplicate-charge reports.', content: 'Collect the order reference and route duplicate charges to billing. Do not promise a reversal time or ask the customer to repeat payment.', updated_at: 'Jul 7, 2026', usage_count: 49 },
  { id: 'KB-005', title: 'Damaged product replacement workflow', category: 'Damaged Product', summary: 'Evidence, packaging, and replacement guidance for damaged goods.', content: 'Ask the customer to keep packaging and provide photos. Offer replacement or refund after damage is confirmed.', updated_at: 'Jul 4, 2026', usage_count: 37 },
  { id: 'KB-006', title: 'Plans, pricing, and sales handoff', category: 'Pricing Question', summary: 'Guidance for plan comparisons without inventing commercial terms.', content: 'Answer only from approved plan information and offer a sales handoff for exact pricing, discounts, or contracts.', updated_at: 'Jul 2, 2026', usage_count: 28 },
]

const countBy = (key: 'status' | 'priority' | 'category') =>
  mockTickets.reduce<Record<string, number>>((counts, ticket) => {
    counts[ticket[key]] = (counts[ticket[key]] ?? 0) + 1
    return counts
  }, {})

const resolved = mockTickets.filter((ticket) => ticket.status === 'Resolved').length

export const mockAnalytics: Analytics = {
  total_tickets: mockTickets.length,
  urgent_tickets: mockTickets.filter((ticket) => ['High', 'Urgent'].includes(ticket.priority)).length,
  resolved_tickets: resolved,
  average_confidence: Math.round(mockTickets.reduce((sum, ticket) => sum + ticket.confidence, 0) / mockTickets.length),
  resolution_rate: Math.round((resolved / mockTickets.length) * 100),
  average_first_response_minutes: 4,
  by_status: countBy('status'),
  by_priority: countBy('priority'),
  by_category: countBy('category'),
  weekly_volume: [
    { day: 'Mon', tickets: 14, resolved: 10 }, { day: 'Tue', tickets: 19, resolved: 15 },
    { day: 'Wed', tickets: 17, resolved: 14 }, { day: 'Thu', tickets: 24, resolved: 18 },
    { day: 'Fri', tickets: 21, resolved: 17 }, { day: 'Sat', tickets: 11, resolved: 9 },
    { day: 'Sun', tickets: 8, resolved: 7 },
  ],
}

