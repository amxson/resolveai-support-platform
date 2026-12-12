import type { Analytics, HealthStatus, KnowledgeArticle, Ticket } from './types'

const daysAgo = (days: number, hours = 0) =>
  new Date(Date.now() - (days * 24 + hours) * 3_600_000).toISOString()

const weekdayLabel = (daysOffset: number) =>
  new Date(Date.now() - daysOffset * 24 * 3_600_000).toLocaleDateString('en-US', {
    weekday: 'short',
  })

const makeSteps = (category: string, priority: string, sentiment: string, articleId: string) => [
  {
    name: 'Triage Agent',
    role: 'Classification & urgency',
    status: 'Completed',
    summary: `Classified as ${category}; ${priority.toLowerCase()} priority with ${sentiment.toLowerCase()} sentiment.`,
    confidence: 94,
    duration_ms: 2,
  },
  {
    name: 'Knowledge Base Agent',
    role: 'Policy retrieval',
    status: 'Completed',
    summary: `Matched ${articleId} with 97% lexical relevance.`,
    confidence: 97,
    duration_ms: 1,
  },
  {
    name: 'Response Writer Agent',
    role: 'Reply drafting',
    status: 'Completed',
    summary: 'Drafted a context-grounded customer reply aligned with retrieved policy.',
    confidence: 92,
    duration_ms: 1,
  },
  {
    name: 'Quality Review Agent',
    role: 'Safety & tone review',
    status: 'Completed',
    summary: 'Verified empathy, policy grounding, unsupported-promise guardrails, and clear next step.',
    confidence: 98,
    duration_ms: 1,
  },
  {
    name: 'Decision Agent',
    role: 'Routing & final action',
    status: 'Completed',
    summary:
      priority === 'Urgent' || priority === 'High'
        ? 'Escalate to specialist reviewer for operator sign-off before sending.'
        : 'Review and edit the suggested reply, then approve to send.',
    confidence: 93,
    duration_ms: 1,
  },
]

export const mockTickets: Ticket[] = [
  {
    id: 'TICK-1042',
    subject: 'Delivery is six days late',
    message:
      'My order was due six days ago and tracking has not moved since Monday. I need it for an event this weekend. Please tell me where it is or refund me.',
    customer: {
      name: 'Maya Thompson',
      email: 'maya.thompson@example.com',
      plan: 'Growth',
      initials: 'MT',
    },
    channel: 'Email',
    reference_id: 'ORD-88412',
    created_at: daysAgo(0, 2),
    updated_at: daysAgo(0, 2),
    category: 'Delivery Issue',
    priority: 'High',
    sentiment: 'Frustrated',
    status: 'Escalated',
    confidence: 94,
    escalation_needed: true,
    suggested_next_action: 'Escalate to shipping operations for operator sign-off before sending',
    reasoning_summary:
      'Message signals align with delivery issue. Operational impact supports high priority with frustrated tone. KB-001 provides the highest-scoring policy match.',
    knowledge_match: {
      article_id: 'KB-001',
      title: 'Delivery delays and carrier escalation',
      excerpt: 'Escalate orders more than five business days late to the shipping operations team.',
      score: 97,
      section: 'Delivery Issue',
    },
    draft_response:
      "Hi Maya,\n\nI'm sorry your shipment is delayed and that tracking has stalled. We're initiating a carrier check and reviewing the shipment status with our fulfillment team. Reference ORD-88412 is attached to this review.\n\nI've flagged this case for specialist review before finalizing the resolution.\n\nBest,\nSupport Team",
    final_response:
      "Hi Maya,\n\nI'm sorry your shipment is delayed and that tracking has stalled. We're initiating a carrier check and reviewing the shipment status with our fulfillment team. Reference ORD-88412 is attached to this review.\n\nI've flagged this case for specialist review before finalizing the resolution.\n\nWe won't promise a new delivery date until the carrier scan is confirmed.\n\nBest,\nSupport Team",
    quality_review: {
      status: 'Passed quality gate',
      score: 98,
      checks: ['Tone and empathy', 'Policy-grounded facts', 'No unsupported SLA promise', 'Clear next action'],
      notes: 'Verified escalation routing, billing/security safeguards, and policy alignment.',
    },
    agent_steps: makeSteps('Delivery Issue', 'High', 'Frustrated', 'KB-001'),
    tags: ['Delivery Issue', 'Frustrated', 'Escalated', 'KB-001'],
    assignee: 'David Park',
    engine_mode: 'Deterministic',
    notes: [],
    events: [
      {
        id: 'evt_seed_1',
        event_type: 'ticket_created',
        actor: 'Maya Thompson',
        detail: 'Submitted via Email',
        created_at: daysAgo(0, 2),
      },
      {
        id: 'evt_seed_2',
        event_type: 'pipeline_completed',
        actor: 'ResolveAI Engine',
        detail: '5-stage triage completed in 6 ms · matched KB-001 (97%)',
        created_at: daysAgo(0, 2),
      },
    ],
    customer_ticket_count: 1,
  },
  {
    id: 'TICK-1039',
    subject: 'Password reset email never arrives',
    message:
      'I have tried the password reset three times but the email never arrives. I am locked out and need access before my client call today.',
    customer: {
      name: 'Daniel Kim',
      email: 'daniel.kim@example.com',
      plan: 'Business',
      initials: 'DK',
    },
    channel: 'Web Form',
    reference_id: 'ACC-31904',
    created_at: daysAgo(0, 5),
    updated_at: daysAgo(0, 5),
    category: 'Account Access',
    priority: 'Urgent',
    sentiment: 'Frustrated',
    status: 'In Review',
    confidence: 95,
    escalation_needed: true,
    suggested_next_action: 'Escalate to account security for operator sign-off before sending',
    reasoning_summary:
      'Message signals align with account access. Operational impact supports urgent priority with frustrated tone. KB-003 provides the highest-scoring policy match.',
    knowledge_match: {
      article_id: 'KB-003',
      title: 'Account recovery and reset troubleshooting',
      excerpt: 'Escalate when reset emails never arrive, repeated attempts lock the account, or compromise is suspected.',
      score: 98,
      section: 'Account Access',
    },
    draft_response:
      "Hi Daniel,\n\nI'm sorry the reset email hasn't reached you and that you're locked out. Please check spam or junk, verify you're using your primary account email, wait ten minutes, and try once more while we check delivery logs. Reference ACC-31904 is attached to this review.\n\nI've flagged this case for specialist review before finalizing the resolution.\n\nBest,\nSupport Team",
    final_response:
      "Hi Daniel,\n\nI'm sorry the reset email hasn't reached you and that you're locked out. Please check spam or junk, verify you're using your primary account email, wait ten minutes, and try once more while we check delivery logs. Reference ACC-31904 is attached to this review.\n\nI've flagged this case for specialist review before finalizing the resolution.\n\nFor your security, please never reply with your password or verification codes.\n\nBest,\nSupport Team",
    quality_review: {
      status: 'Passed quality gate',
      score: 98,
      checks: ['Tone and empathy', 'Policy-grounded facts', 'No unsupported SLA promise', 'Clear next action'],
      notes: 'Verified escalation routing, billing/security safeguards, and policy alignment.',
    },
    agent_steps: makeSteps('Account Access', 'Urgent', 'Frustrated', 'KB-003'),
    tags: ['Account Access', 'Frustrated', 'Escalated', 'KB-003'],
    assignee: 'Maya Lin',
    engine_mode: 'Deterministic',
    notes: [],
    events: [
      {
        id: 'evt_seed_3',
        event_type: 'ticket_created',
        actor: 'Daniel Kim',
        detail: 'Submitted via Web Form',
        created_at: daysAgo(0, 5),
      },
    ],
    customer_ticket_count: 1,
  },
  {
    id: 'TICK-1037',
    subject: 'Refund for unopened headset',
    message:
      'I ordered the wrong headset last week. It is still sealed in the box. Can I return it for a refund to my original card?',
    customer: {
      name: 'Sofia Martinez',
      email: 'sofia.martinez@example.com',
      plan: 'Starter',
      initials: 'SM',
    },
    channel: 'Email',
    reference_id: 'ORD-87105',
    created_at: daysAgo(1, 3),
    updated_at: daysAgo(1, 3),
    category: 'Refund Request',
    priority: 'Medium',
    sentiment: 'Neutral',
    status: 'Resolved',
    confidence: 95,
    escalation_needed: false,
    suggested_next_action: 'Response approved; monitor thread for customer follow-up',
    reasoning_summary:
      'Message signals align with refund request. Operational impact supports medium priority with neutral tone. KB-002 provides the highest-scoring policy match.',
    knowledge_match: {
      article_id: 'KB-002',
      title: 'Refund eligibility and payment routing',
      excerpt: 'Unopened items can usually be refunded within 30 days of delivery.',
      score: 98,
      section: 'Refund Request',
    },
    draft_response:
      "Hi Sofia,\n\nThanks for reaching out about a return and refund. Items returned unopened within 30 days are eligible for review back to your original payment method. Please confirm your order number if it isn't already attached. Reference ORD-87105 is attached to this review.\n\nBest,\nSupport Team",
    final_response:
      "Hi Sofia,\n\nThanks for reaching out about a return and refund. Items returned unopened within 30 days are eligible for review back to your original payment method. Please confirm your order number if it isn't already attached. Reference ORD-87105 is attached to this review.\n\nWe'll confirm the verified next step as soon as review is complete.\n\nBest,\nSupport Team",
    quality_review: {
      status: 'Passed quality gate',
      score: 99,
      checks: ['Tone and empathy', 'Policy-grounded facts', 'No unsupported SLA promise', 'Clear next action'],
      notes: 'Verified tone, policy grounding, and added a safeguard against premature commitments.',
    },
    agent_steps: makeSteps('Refund Request', 'Medium', 'Neutral', 'KB-002'),
    tags: ['Refund Request', 'Neutral', 'Standard', 'KB-002'],
    assignee: 'Samira Okafor',
    approved_at: daysAgo(1, 2),
    approved_by: 'Samira Okafor',
    engine_mode: 'Deterministic',
    notes: [],
    events: [],
    customer_ticket_count: 1,
  },
  {
    id: 'TICK-1032',
    subject: 'Question about team pricing',
    message:
      'We are a team of 12 and are comparing plans. Does the Business tier include priority support and consolidated billing?',
    customer: {
      name: 'Noah Williams',
      email: 'noah.williams@example.com',
      plan: 'Starter',
      initials: 'NW',
    },
    channel: 'Chat',
    created_at: daysAgo(2, 4),
    updated_at: daysAgo(2, 4),
    category: 'Pricing Question',
    priority: 'Low',
    sentiment: 'Neutral',
    status: 'Resolved',
    confidence: 93,
    escalation_needed: false,
    suggested_next_action: 'Response approved; monitor thread for customer follow-up',
    reasoning_summary:
      'Message signals align with pricing question. Operational impact supports low priority with neutral tone. KB-006 provides the highest-scoring policy match.',
    knowledge_match: {
      article_id: 'KB-006',
      title: 'Plans, pricing, and sales handoff',
      excerpt: 'Answer only from approved plan documentation.',
      score: 96,
      section: 'Pricing Question',
    },
    draft_response:
      'Hi Noah,\n\nThanks for reaching out about our plans and team options. A specialist is reviewing your team requirements to confirm exact plan features and billing terms without guesswork.\n\nBest,\nSupport Team',
    final_response:
      "Hi Noah,\n\nThanks for reaching out about our plans and team options. A specialist is reviewing your team requirements to confirm exact plan features and billing terms without guesswork.\n\nWe'll confirm the verified next step as soon as review is complete.\n\nBest,\nSupport Team",
    quality_review: {
      status: 'Passed quality gate',
      score: 97,
      checks: ['Tone and empathy', 'Policy-grounded facts', 'No unsupported SLA promise', 'Clear next action'],
      notes: 'Verified tone, policy grounding, and added a safeguard against premature commitments.',
    },
    agent_steps: makeSteps('Pricing Question', 'Low', 'Neutral', 'KB-006'),
    tags: ['Pricing Question', 'Neutral', 'Standard', 'KB-006'],
    assignee: 'Maya Lin',
    approved_at: daysAgo(2, 3),
    approved_by: 'Maya Lin',
    engine_mode: 'Deterministic',
    notes: [],
    events: [],
    customer_ticket_count: 1,
  },
  {
    id: 'TICK-1028',
    subject: 'Checkout fails after payment',
    message:
      'Checkout shows an error after I submit payment, but my card now has two pending charges. This is the third time it has happened and I am very frustrated.',
    customer: {
      name: 'Aisha Patel',
      email: 'aisha.patel@example.com',
      plan: 'Growth',
      initials: 'AP',
    },
    channel: 'Web Form',
    reference_id: 'PAY-55219',
    created_at: daysAgo(3, 2),
    updated_at: daysAgo(3, 2),
    category: 'Technical Bug',
    priority: 'High',
    sentiment: 'Negative',
    status: 'Escalated',
    confidence: 97,
    escalation_needed: true,
    suggested_next_action: 'Escalate to engineering and billing for operator sign-off before sending',
    reasoning_summary:
      'Message signals align with technical bug. Operational impact supports high priority with negative tone. KB-004 provides the highest-scoring policy match.',
    knowledge_match: {
      article_id: 'KB-004',
      title: 'Duplicate charges and checkout errors',
      excerpt: 'Do not promise a reversal time or ask the customer to repeat payment while review is active.',
      score: 98,
      section: 'Technical Bug',
    },
    draft_response:
      "Hi Aisha,\n\nI'm sorry you ran into an error during checkout and saw unexpected payment activity. We're tracing the transaction logs and having billing inspect the payment state. Reference PAY-55219 is attached to this review.\n\nI've flagged this case for specialist review before finalizing the resolution.\n\nBest,\nSupport Team",
    final_response:
      "Hi Aisha,\n\nI'm sorry you ran into an error during checkout and saw unexpected payment activity. We're tracing the transaction logs and having billing inspect the payment state. Reference PAY-55219 is attached to this review.\n\nI've flagged this case for specialist review before finalizing the resolution.\n\nPlease do not retry payment while the transaction state is being verified.\n\nBest,\nSupport Team",
    quality_review: {
      status: 'Passed quality gate',
      score: 99,
      checks: ['Tone and empathy', 'Policy-grounded facts', 'No unsupported SLA promise', 'Clear next action'],
      notes: 'Verified escalation routing, billing/security safeguards, and policy alignment.',
    },
    agent_steps: makeSteps('Technical Bug', 'High', 'Negative', 'KB-004'),
    tags: ['Technical Bug', 'Negative', 'Escalated', 'KB-004'],
    assignee: 'David Park',
    engine_mode: 'Deterministic',
    notes: [],
    events: [],
    customer_ticket_count: 1,
  },
  {
    id: 'TICK-1024',
    subject: 'Damaged blender in delivery',
    message:
      'The blender arrived cracked and the box was crushed. I am disappointed and need a safe replacement, not another damaged unit.',
    customer: {
      name: 'Ethan Brooks',
      email: 'ethan.brooks@example.com',
      plan: 'Starter',
      initials: 'EB',
    },
    channel: 'Email',
    reference_id: 'ORD-86042',
    created_at: daysAgo(5, 1),
    updated_at: daysAgo(5, 1),
    category: 'Damaged Product',
    priority: 'Medium',
    sentiment: 'Frustrated',
    status: 'Resolved',
    confidence: 95,
    escalation_needed: false,
    suggested_next_action: 'Response approved; monitor thread for customer follow-up',
    reasoning_summary:
      'Message signals align with damaged product. Operational impact supports medium priority with frustrated tone. KB-005 provides the highest-scoring policy match.',
    knowledge_match: {
      article_id: 'KB-005',
      title: 'Damaged product replacement workflow',
      excerpt: 'Offer a replacement or refund after damage is confirmed.',
      score: 97,
      section: 'Damaged Product',
    },
    draft_response:
      "Hi Ethan,\n\nI'm sorry your order arrived damaged. Please keep the original packaging and share photos of the damage if you haven't already so we can arrange a replacement or refund. Reference ORD-86042 is attached to this review.\n\nBest,\nSupport Team",
    final_response:
      "Hi Ethan,\n\nI'm sorry your order arrived damaged. Please keep the original packaging and share photos of the damage if you haven't already so we can arrange a replacement or refund. Reference ORD-86042 is attached to this review.\n\nWe'll confirm the verified next step as soon as review is complete.\n\nBest,\nSupport Team",
    quality_review: {
      status: 'Passed quality gate',
      score: 98,
      checks: ['Tone and empathy', 'Policy-grounded facts', 'No unsupported SLA promise', 'Clear next action'],
      notes: 'Verified tone, policy grounding, and added a safeguard against premature commitments.',
    },
    agent_steps: makeSteps('Damaged Product', 'Medium', 'Frustrated', 'KB-005'),
    tags: ['Damaged Product', 'Frustrated', 'Standard', 'KB-005'],
    assignee: 'Samira Okafor',
    approved_at: daysAgo(5, 0),
    approved_by: 'Samira Okafor',
    engine_mode: 'Deterministic',
    notes: [],
    events: [],
    customer_ticket_count: 1,
  },
]

export const mockKnowledge: KnowledgeArticle[] = [
  {
    id: 'KB-001',
    title: 'Delivery delays and carrier escalation',
    category: 'Delivery Issue',
    summary: 'Steps for delayed shipments, stalled tracking, and carrier checks.',
    content:
      'Ask customers to monitor recent tracking for 24–48 hours. When tracking has not updated for more than three business days, offer a carrier check. Escalate orders more than five business days late to the shipping operations team.',
    updated_at: 'Nov 18, 2026',
    usage_count: 84,
  },
  {
    id: 'KB-002',
    title: 'Refund eligibility and payment routing',
    category: 'Refund Request',
    summary: 'Eligibility rules for unopened items and original payment refunds.',
    content:
      'Unopened items can usually be refunded within 30 days of delivery. Confirm the order number and route approved refunds to the original payment method. Delayed-shipment refund requests or policy exceptions require specialist review.',
    updated_at: 'Nov 16, 2026',
    usage_count: 61,
  },
  {
    id: 'KB-003',
    title: 'Account recovery and reset troubleshooting',
    category: 'Account Access',
    summary: 'Safe reset steps and escalation triggers for locked accounts.',
    content:
      'Ask the customer to check spam, wait ten minutes, and retry with the account email. Escalate when reset emails never arrive, repeated attempts lock the account, or compromise is suspected. Never request passwords or one-time verification codes.',
    updated_at: 'Nov 14, 2026',
    usage_count: 73,
  },
  {
    id: 'KB-004',
    title: 'Duplicate charges and checkout errors',
    category: 'Technical Bug',
    summary: 'Billing-safe response guidance for checkout and duplicate-charge reports.',
    content:
      'Acknowledge the impact, collect the order reference, and route duplicate charges or failed confirmations to billing and engineering. Do not promise a reversal time or ask the customer to repeat payment while review is active.',
    updated_at: 'Nov 12, 2026',
    usage_count: 49,
  },
  {
    id: 'KB-005',
    title: 'Damaged product replacement workflow',
    category: 'Damaged Product',
    summary: 'Evidence, packaging, and replacement guidance for damaged goods.',
    content:
      'Apologize, ask the customer to keep the packaging, and request photos if none were supplied. Offer a replacement or refund after damage is confirmed. Safety concerns require immediate escalation.',
    updated_at: 'Nov 09, 2026',
    usage_count: 37,
  },
  {
    id: 'KB-006',
    title: 'Plans, pricing, and sales handoff',
    category: 'Pricing Question',
    summary: 'Guidance for plan comparisons without inventing commercial terms.',
    content:
      'Answer only from approved plan documentation. If exact seat pricing, volume discounts, or consolidated billing terms require confirmation, route to a sales specialist rather than quoting unverified commercial figures.',
    updated_at: 'Nov 05, 2026',
    usage_count: 28,
  },
]

export const mockAnalytics: Analytics = {
  total_tickets: 6,
  open_tickets: 3,
  urgent_tickets: 3,
  resolved_tickets: 3,
  approved_tickets: 3,
  average_confidence: 95,
  resolution_rate: 50,
  escalation_rate: 50,
  policy_coverage_rate: 100,
  average_first_response_minutes: 4,
  engine_mode: 'Deterministic',
  by_status: { New: 0, 'In Review': 1, Escalated: 2, Resolved: 3 },
  by_priority: { Low: 1, Medium: 2, High: 2, Urgent: 1 },
  by_category: {
    'Delivery Issue': 1,
    'Account Access': 1,
    'Refund Request': 1,
    'Pricing Question': 1,
    'Technical Bug': 1,
    'Damaged Product': 1,
  },
  weekly_volume: [
    { day: weekdayLabel(6), tickets: 0, resolved: 0 },
    { day: weekdayLabel(5), tickets: 1, resolved: 1 },
    { day: weekdayLabel(4), tickets: 0, resolved: 0 },
    { day: weekdayLabel(3), tickets: 1, resolved: 0 },
    { day: weekdayLabel(2), tickets: 1, resolved: 1 },
    { day: weekdayLabel(1), tickets: 1, resolved: 1 },
    { day: weekdayLabel(0), tickets: 2, resolved: 0 },
  ],
  stage_metrics: [
    { stage: 'Triage Agent', avg_confidence: 94, avg_duration_ms: 2, runs: 6 },
    { stage: 'Knowledge Base Agent', avg_confidence: 97, avg_duration_ms: 1, runs: 6 },
    { stage: 'Response Writer Agent', avg_confidence: 92, avg_duration_ms: 1, runs: 6 },
    { stage: 'Quality Review Agent', avg_confidence: 98, avg_duration_ms: 1, runs: 6 },
    { stage: 'Decision Agent', avg_confidence: 93, avg_duration_ms: 1, runs: 6 },
  ],
}

export const mockHealth: HealthStatus = {
  status: 'offline',
  mode: 'Offline',
  version: '2.0.0',
  ai_provider_configured: false,
  message: 'Backend API unavailable; running against local fallback state.',
  storage: 'browser-memory',
  ticket_count: 6,
  max_tickets: 500,
  writes_per_minute: 30,
  max_concurrency: 2,
  knowledge_articles: 6,
}
