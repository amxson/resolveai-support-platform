"""Deterministic rules workflow plus optional CrewAI execution adapter."""

from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Any

from app.config import Settings
from app.data import KNOWLEDGE_ARTICLES
from app.models import (
    AgentStep,
    Customer,
    KnowledgeMatch,
    QualityReview,
    Ticket,
    TicketCreate,
)


CATEGORY_RULES = [
    ("Technical Bug", ("bug", "error", "checkout", "crash", "not working")),
    ("Payment Issue", ("charged", "billing", "payment", "declined", "overcharged", "double charge")),
    ("Refund Request", ("refund", "return", "money back")),
    ("Account Access", ("login", "log in", "password", "locked out", "reset")),
    ("Damaged Product", ("damaged", "cracked", "broken", "crushed")),
    ("Delivery Issue", ("delivery", "tracking", "shipment", "package", "late", "delayed")),
    ("Pricing Question", ("pricing", "plan", "plans", "tier", "team")),
]

NEGATIVE_WORDS = ("angry", "frustrated", "disappointed", "unacceptable", "third time")
URGENT_WORDS = ("urgent", "today", "immediately", "locked out", "safety", "event this weekend")


def _has_keyword(text: str, keyword: str) -> bool:
    return re.search(rf"\b{re.escape(keyword)}\b", text) is not None


PROMISE_PATTERN = re.compile(
    r"\bguarantee|\bwithin \d+ (?:hours?|days?|minutes?)\b|\b(?:has|have) been (?:refunded|approved)\b",
    re.IGNORECASE,
)

STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do",
        "for", "from", "has", "have", "i", "if", "in", "is", "it", "me", "my",
        "no", "not", "of", "on", "or", "our", "please", "so", "that", "the",
        "this", "to", "was", "we", "were", "what", "when", "where", "with",
        "you", "your",
    }
)


def _content_tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if len(token) > 2 and token not in STOPWORDS
    }


class WorkflowService:
    """Run the deterministic rules workflow without requiring external services."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def mode(self) -> str:
        if not self.settings.demo_mode and self.settings.gemini_api_key:
            return "CrewAI"
        return "Demo"

    def create_ticket(self, ticket_id: str, payload: TicketCreate) -> Ticket:
        now = datetime.now(timezone.utc)
        initials = "".join(part[0] for part in payload.customer_name.split()[:2]).upper()
        return Ticket(
            id=ticket_id,
            subject=payload.subject,
            message=payload.message,
            customer=Customer(
                name=payload.customer_name,
                email=payload.customer_email,
                initials=initials,
            ),
            channel=payload.channel,
            reference_id=payload.reference_id,
            created_at=now,
            updated_at=now,
        )

    def analyze(self, ticket: Ticket, status_override: str | None = None) -> Ticket:
        """Analyze one ticket, falling back safely when AI mode is unavailable."""
        if self.mode == "CrewAI":
            try:
                from app.services.crewai_adapter import run_crewai_workflow

                return run_crewai_workflow(ticket, self.settings)
            except Exception:
                if not self.settings.fallback_on_ai_error:
                    raise

        return self._run_demo_workflow(ticket, status_override=status_override)

    def _run_demo_workflow(self, ticket: Ticket, status_override: str | None = None) -> Ticket:
        message = ticket.message.lower()
        combined_text = f"{ticket.subject} {ticket.message}"

        # Stage 1: Triage
        t0 = time.perf_counter()
        category = self._classify(message)
        sentiment = self._sentiment(message)
        priority = self._priority(message, category, sentiment)
        confidence = self._confidence(category, message)
        triage_ms = int(round((time.perf_counter() - t0) * 1000))

        # Stage 2: Policy lookup
        t0 = time.perf_counter()
        article, overlap_score = self._match_article(combined_text, category)
        policy_ms = int(round((time.perf_counter() - t0) * 1000))

        # Stage 3: Draft reply
        t0 = time.perf_counter()
        delay_risk = any(signal in message for signal in ("delayed", "late", "six days", "6 days"))
        low_evidence = confidence <= 40
        escalation_needed = (
            low_evidence
            or priority == "Urgent"
            or category in {"Technical Bug"}
            or (priority == "High" and category in {"Delivery Issue", "Payment Issue", "Account Access"})
            or (category == "Refund Request" and delay_risk)
        )
        draft = self._draft_reply(ticket, category, escalation_needed)
        draft_ms = int(round((time.perf_counter() - t0) * 1000))

        # Stage 4: Quality check
        t0 = time.perf_counter()
        final = self._polish_reply(draft, category)
        qa_results = self._check_reply(ticket, final)
        qa_checks = [label for label, passed in qa_results if passed]
        qa_score = round(100 * len(qa_checks) / len(qa_results))
        qa_ms = int(round((time.perf_counter() - t0) * 1000))

        # Stage 5: Routing
        t0 = time.perf_counter()
        status = status_override or ("Escalated" if escalation_needed else "In Review")
        next_action = self._next_action(category, escalation_needed, status)
        routing_ms = int(round((time.perf_counter() - t0) * 1000))

        knowledge_match = (
            KnowledgeMatch(
                article_id=article["id"],
                title=article["title"],
                excerpt=article["summary"],
                score=overlap_score,
                section=article["category"],
            )
            if article
            else None
        )
        steps = [
            AgentStep(
                name="Triage",
                role="Classification & urgency",
                summary=f"Classified as {category}; {priority.lower()} priority with {sentiment.lower()} sentiment.",
                confidence=confidence,
                duration_ms=triage_ms,
            ),
            AgentStep(
                name="Policy lookup",
                role="Keyword overlap retrieval",
                summary=(
                    f"Matched {article['id']} with {overlap_score}% keyword overlap."
                    if article
                    else "No policy article shares a keyword with this ticket."
                ),
                confidence=overlap_score,
                duration_ms=policy_ms,
            ),
            AgentStep(
                name="Draft reply",
                role="Template reply drafting",
                summary=f"Filled the {category.lower()} reply template.",
                duration_ms=draft_ms,
            ),
            AgentStep(
                name="Quality check",
                role="Reply wording checks",
                summary=f"{len(qa_checks)} of {len(qa_results)} wording checks passed. A person still reviews the reply.",
                confidence=qa_score,
                duration_ms=qa_ms,
            ),
            AgentStep(
                name="Routing",
                role="Routing & final action",
                summary=f"Recommended: {next_action}",
                duration_ms=routing_ms,
            ),
        ]

        return ticket.model_copy(
            update={
                "category": category,
                "priority": priority,
                "sentiment": sentiment,
                "status": status,
                "confidence": confidence,
                "escalation_needed": escalation_needed,
                "suggested_next_action": next_action,
                "reasoning_summary": self._reasoning(category, priority, sentiment, article["id"] if article else None),
                "knowledge_match": knowledge_match,
                "draft_response": draft,
                "final_response": final,
                "quality_review": QualityReview(
                    status="Needs human review" if low_evidence else "Ready for human review",
                    score=qa_score,
                    checks=qa_checks,
                    notes=(
                        "No category keywords matched; routed to a human specialist for manual triage."
                        if low_evidence
                        else "Only the wording was checked. A person should confirm the policy before sending."
                    ),
                ),
                "agent_steps": steps,
                "tags": [category, sentiment, "Demo data"],
                "updated_at": datetime.now(timezone.utc),
            }
        )

    @staticmethod
    def _category_scores(message: str) -> list[tuple[int, str]]:
        return [
            (sum(_has_keyword(message, keyword) for keyword in keywords), category)
            for category, keywords in CATEGORY_RULES
        ]

    @classmethod
    def _classify(cls, message: str) -> str:
        scores = cls._category_scores(message)
        best_score, best_category = max(scores, key=lambda item: item[0])
        return best_category if best_score else "General Question"

    @staticmethod
    def _sentiment(message: str) -> str:
        negative_hits = sum(_has_keyword(message, word) for word in NEGATIVE_WORDS)
        if negative_hits >= 2:
            return "Negative"
        if negative_hits == 1 or any(_has_keyword(message, word) for word in ("need", "never", "fails", "late")):
            return "Frustrated"
        if any(_has_keyword(message, word) for word in ("thank", "appreciate", "please")):
            return "Positive"
        return "Neutral"

    @staticmethod
    def _priority(message: str, category: str, sentiment: str) -> str:
        if any(_has_keyword(message, word) for word in URGENT_WORDS) and category in {
            "Technical Bug",
            "Account Access",
            "Damaged Product",
        }:
            return "Urgent"
        if (
            category == "Technical Bug"
            or _has_keyword(message, "charged")
            or any(_has_keyword(message, delay) for delay in ("six days", "6 days"))
        ):
            return "High"
        if sentiment in {"Frustrated", "Negative"} or category in {"Refund Request", "Delivery Issue"}:
            return "Medium"
        return "Low"

    @classmethod
    def _confidence(cls, category: str, message: str) -> int:
        scores = sorted(cls._category_scores(message), key=lambda item: item[0], reverse=True)
        best_score = scores[0][0] if scores else 0
        if best_score == 0:
            return 40
        second_score = scores[1][0] if len(scores) > 1 else 0
        margin = best_score - second_score
        return min(95, 55 + margin * 10 + min(best_score, 3) * 3)

    @staticmethod
    def _match_article(ticket_text: str, category: str) -> tuple[dict[str, Any] | None, int]:
        ticket_tokens = _content_tokens(ticket_text)
        best_article = None
        best_key = (0, 0, 0)
        best_score = 0

        for article in KNOWLEDGE_ARTICLES:
            article_text = f"{article['title']} {article['summary']} {article['content']} {article['category']}"
            article_tokens = _content_tokens(article_text)
            shared_count = len(ticket_tokens & article_tokens)
            denom = max(1, min(len(ticket_tokens), len(article_tokens))) if ticket_tokens else 1
            if not shared_count:
                continue
            overlap_pct = int(round((shared_count / denom) * 100))
            category_tiebreak = 1 if article["category"] == category else 0
            rank_key = (shared_count, overlap_pct, category_tiebreak)
            if rank_key > best_key:
                best_key = rank_key
                best_article = article
                best_score = min(100, overlap_pct)

        return best_article, best_score

    @staticmethod
    def _reasoning(category: str, priority: str, sentiment: str, article_id: str | None) -> str:
        policy = (
            f"{article_id} is the closest demo policy."
            if article_id
            else "No demo policy matched, so a person should choose one."
        )
        return (
            f"The message contains signals most consistent with {category.lower()}. "
            f"Impact and timing support a {priority.lower()} priority, while the language reads as "
            f"{sentiment.lower()}. {policy}"
        )

    @staticmethod
    def _next_action(category: str, escalation_needed: bool, status: str) -> str:
        if status == "Resolved":
            return "Send the reviewed reply and keep the ticket available for follow-up"
        if escalation_needed:
            team = {
                "Technical Bug": "engineering and billing",
                "Account Access": "account security",
                "Delivery Issue": "shipping operations",
                "Payment Issue": "billing",
                "Refund Request": "refunds and shipping operations",
            }.get(category, "a support specialist")
            return f"Route to {team} for human review before sending"
        return "Approve the suggested reply or edit it before sending"

    @staticmethod
    def _draft_reply(ticket: Ticket, category: str, escalation_needed: bool) -> str:
        first_name = ticket.customer.name.split()[0]
        message = ticket.message.lower()
        delayed_refund = category == "Refund Request" and any(
            signal in message for signal in ("delayed", "late", "tracking", "shipment", "delivery")
        )
        openers = {
            "Delivery Issue": "I’m sorry about the trouble with your delivery.",
            "Refund Request": "I can help with your refund request.",
            "Account Access": "I’m sorry you’re having trouble getting into your account.",
            "Technical Bug": "I’m sorry you ran into this problem.",
            "Damaged Product": "I’m sorry your item arrived damaged.",
            "Pricing Question": "Thanks for asking about our plans.",
            "Payment Issue": "I’m sorry about the problem with your payment.",
        }
        actions = {
            "Delivery Issue": "We’ll check the tracking with the carrier and review the order with our shipping team.",
            "Refund Request": "An unopened item can usually be refunded up to 30 days after delivery, and an opened one may need a review. Please reply with the order number so we can check yours.",
            "Account Access": "If you’re waiting for a reset email, please check spam or junk, confirm you’re using the account email, and try once more after ten minutes. We’ll review the account access on our side.",
            "Technical Bug": "We’ll pass the details to engineering. If a payment was involved, please don’t retry it while we check.",
            "Damaged Product": "Please keep the packaging and send photos of the damage if you have not already. We’ll review them for a replacement or refund.",
            "Pricing Question": "Plan details can change, so a sales specialist should confirm the exact terms for you.",
            "Payment Issue": "Our billing team will review the payment. Please reply with the order or invoice number if you have it.",
        }
        if delayed_refund:
            openers["Refund Request"] = "I’m sorry your order is delayed and that you haven’t received a clear update."
            actions["Refund Request"] = (
                "We’ll check the latest shipment status and review the refund options available for your order."
            )
        reference = f" We’ll use reference {ticket.reference_id} during the review." if ticket.reference_id else ""
        escalation = " I’ve flagged this for specialist review before any reply is sent." if escalation_needed else ""
        return f"Hi {first_name},\n\n{openers.get(category, 'Thanks for contacting support.')} {actions.get(category, 'We’ll review the details and confirm the next best step.')}{reference}\n\n{escalation}\n\nBest,\nSupport team"

    @staticmethod
    def _polish_reply(draft: str, category: str) -> str:
        suffix = {
            "Delivery Issue": "We won’t promise a delivery date until the carrier check is complete.",
            "Technical Bug": "We’ll keep the ticket open until the problem is confirmed fixed.",
            "Account Access": "For security, please do not send your password or verification code.",
        }.get(category, "We’ll keep the next step clear and update the ticket after review.")
        return draft.replace("\n\nBest,", f"\n\n{suffix}\n\nBest,")

    @staticmethod
    def _check_reply(ticket: Ticket, reply: str) -> list[tuple[str, bool]]:
        """Check wording only. Nothing here verifies the facts or the policy."""
        first_name = ticket.customer.name.split()[0]
        return [
            ("Greets the customer by name", reply.startswith(f"Hi {first_name},")),
            ("No guarantee or fixed deadline", PROMISE_PATTERN.search(reply) is None),
            ("Says what happens next", "We’ll" in reply or "will review" in reply),
        ]

    def build_demo_tickets(self, rows: list[dict[str, Any]]) -> list[Ticket]:
        results: list[Ticket] = []
        for row in rows:
            created = datetime.fromisoformat(row["created_at"])
            initials = "".join(part[0] for part in row["customer_name"].split()[:2]).upper()
            ticket = Ticket(
                id=row["id"],
                subject=row["subject"],
                message=row["message"],
                customer=Customer(
                    name=row["customer_name"],
                    email=row["customer_email"],
                    plan=row["plan"],
                    initials=initials,
                ),
                channel=row["channel"],
                created_at=created,
                updated_at=created,
            )
            results.append(self._run_demo_workflow(ticket, status_override=row["status"]))
        return results
