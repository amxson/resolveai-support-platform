"""Initial seed tickets and support policy articles."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


def build_seed_tickets(now: datetime | None = None) -> list[dict[str, Any]]:
    """Build initial operational tickets with timestamps anchored to the current week."""
    anchor = (now or datetime.now(timezone.utc)).replace(microsecond=0)

    def ts(days_ago: int, hours_ago: int = 0, minutes_ago: int = 0) -> str:
        return (
            anchor - timedelta(days=days_ago, hours=hours_ago, minutes=minutes_ago)
        ).isoformat()

    return [
        {
            "id": "TICK-1042",
            "subject": "Delivery is six days late",
            "customer_name": "Maya Thompson",
            "customer_email": "maya.thompson@example.com",
            "plan": "Growth",
            "channel": "Email",
            "reference_id": "ORD-88412",
            "message": "My order was due six days ago and tracking has not moved since Monday. I need it for an event this weekend. Please tell me where it is or refund me.",
            "created_at": ts(0, hours_ago=2),
            "status": "Escalated",
            "assignee": "David Park",
        },
        {
            "id": "TICK-1039",
            "subject": "Password reset email never arrives",
            "customer_name": "Daniel Kim",
            "customer_email": "daniel.kim@example.com",
            "plan": "Business",
            "channel": "Web Form",
            "reference_id": "ACC-31904",
            "message": "I have tried the password reset three times but the email never arrives. I am locked out and need access before my client call today.",
            "created_at": ts(0, hours_ago=5),
            "status": "In Review",
            "assignee": "Maya Lin",
        },
        {
            "id": "TICK-1037",
            "subject": "Refund for unopened headset",
            "customer_name": "Sofia Martinez",
            "customer_email": "sofia.martinez@example.com",
            "plan": "Starter",
            "channel": "Email",
            "reference_id": "ORD-87105",
            "message": "I ordered the wrong headset last week. It is still sealed in the box. Can I return it for a refund to my original card?",
            "created_at": ts(1, hours_ago=3),
            "status": "Resolved",
            "assignee": "Samira Okafor",
        },
        {
            "id": "TICK-1032",
            "subject": "Question about team pricing",
            "customer_name": "Noah Williams",
            "customer_email": "noah.williams@example.com",
            "plan": "Starter",
            "channel": "Chat",
            "message": "We are a team of 12 and are comparing plans. Does the Business tier include priority support and consolidated billing?",
            "created_at": ts(2, hours_ago=4),
            "status": "Resolved",
            "assignee": "Maya Lin",
        },
        {
            "id": "TICK-1028",
            "subject": "Checkout fails after payment",
            "customer_name": "Aisha Patel",
            "customer_email": "aisha.patel@example.com",
            "plan": "Growth",
            "channel": "Web Form",
            "reference_id": "PAY-55219",
            "message": "Checkout shows an error after I submit payment, but my card now has two pending charges. This is the third time it has happened and I am very frustrated.",
            "created_at": ts(3, hours_ago=2),
            "status": "Escalated",
            "assignee": "David Park",
        },
        {
            "id": "TICK-1024",
            "subject": "Damaged blender in delivery",
            "customer_name": "Ethan Brooks",
            "customer_email": "ethan.brooks@example.com",
            "plan": "Starter",
            "channel": "Email",
            "reference_id": "ORD-86042",
            "message": "The blender arrived cracked and the box was crushed. I am disappointed and need a safe replacement, not another damaged unit.",
            "created_at": ts(5, hours_ago=1),
            "status": "Resolved",
            "assignee": "Samira Okafor",
        },
    ]


DEMO_TICKETS = build_seed_tickets()


KNOWLEDGE_ARTICLES = [
    {
        "id": "KB-001",
        "title": "Delivery delays and carrier escalation",
        "category": "Delivery Issue",
        "summary": "Steps for delayed shipments, stalled tracking, and carrier checks.",
        "content": (
            "Ask customers to monitor recent tracking for 24–48 hours. When tracking has not "
            "updated for more than three business days, offer a carrier check. Escalate orders "
            "more than five business days late to the shipping operations team."
        ),
        "updated_at": "Nov 18, 2026",
        "usage_count": 84,
    },
    {
        "id": "KB-002",
        "title": "Refund eligibility and payment routing",
        "category": "Refund Request",
        "summary": "Eligibility rules for unopened items and original payment refunds.",
        "content": (
            "Unopened items can usually be refunded within 30 days of delivery. Confirm the "
            "order number and route approved refunds to the original payment method. "
            "Delayed-shipment refund requests or policy exceptions require specialist review."
        ),
        "updated_at": "Nov 16, 2026",
        "usage_count": 61,
    },
    {
        "id": "KB-003",
        "title": "Account recovery and reset troubleshooting",
        "category": "Account Access",
        "summary": "Safe reset steps and escalation triggers for locked accounts.",
        "content": (
            "Ask the customer to check spam, wait ten minutes, and retry with the account email. "
            "Escalate when reset emails never arrive, repeated attempts lock the account, or "
            "compromise is suspected. Never request passwords or one-time verification codes."
        ),
        "updated_at": "Nov 14, 2026",
        "usage_count": 73,
    },
    {
        "id": "KB-004",
        "title": "Duplicate charges and checkout errors",
        "category": "Technical Bug",
        "summary": "Billing-safe response guidance for checkout and duplicate-charge reports.",
        "content": (
            "Acknowledge the impact, collect the order reference, and route duplicate charges or "
            "failed confirmations to billing and engineering. Do not promise a reversal time or "
            "ask the customer to repeat payment while review is active."
        ),
        "updated_at": "Nov 12, 2026",
        "usage_count": 49,
    },
    {
        "id": "KB-005",
        "title": "Damaged product replacement workflow",
        "category": "Damaged Product",
        "summary": "Evidence, packaging, and replacement guidance for damaged goods.",
        "content": (
            "Apologize, ask the customer to keep the packaging, and request photos if none were "
            "supplied. Offer a replacement or refund after damage is confirmed. Safety concerns "
            "require immediate escalation."
        ),
        "updated_at": "Nov 09, 2026",
        "usage_count": 37,
    },
    {
        "id": "KB-006",
        "title": "Plans, pricing, and sales handoff",
        "category": "Pricing Question",
        "summary": "Guidance for plan comparisons without inventing commercial terms.",
        "content": (
            "Answer only from approved plan documentation. If exact seat pricing, volume "
            "discounts, or consolidated billing terms require confirmation, route to a sales "
            "specialist rather than quoting unverified commercial figures."
        ),
        "updated_at": "Nov 05, 2026",
        "usage_count": 28,
    },
]
