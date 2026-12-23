"""Ticket triage: a live model when one is configured, keyword rules otherwise."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from time import perf_counter
from typing import Any
from uuid import uuid4

from app.config import Settings
from app.data import KNOWLEDGE_ARTICLES
from app.services.ai_triage import (
    MAX_POLICIES,
    AITriage,
    TriageResult,
    TriageUnavailable,
    check_reply,
    cited_policy,
    first_name,
)
from app.models import (
    AgentStep,
    Customer,
    KnowledgeArticle,
    KnowledgeMatch,
    QualityReview,
    Ticket,
    TicketCreate,
    TicketEvent,
)

CATEGORY_RULES = [
    ("Technical Bug", ("bug", "error", "checkout", "crash", "not working", "500", "timeout")),
    ("Payment Issue", ("charged", "billing", "payment", "card", "invoice", "pending charge")),
    ("Refund Request", ("refund", "return", "money back", "wrong item")),
    ("Account Access", ("login", "log in", "password", "locked out", "reset", "sso", "2fa", "mfa")),
    ("Damaged Product", ("damaged", "cracked", "broken", "crushed", "defective")),
    ("Delivery Issue", ("delivery", "tracking", "shipment", "package", "late", "delayed", "carrier")),
    ("Pricing Question", ("pricing", "plan", "tier", "seat", "seats", "enterprise", "quote")),
]

NEGATIVE_WORDS = ("angry", "frustrated", "disappointed", "unacceptable", "third time", "ridiculous")
URGENT_WORDS = ("urgent", "today", "immediately", "locked out", "safety", "event this weekend", "outage")
MIN_POLICY_MATCH = 76

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "have", "has", "had",
    "are", "was", "were", "been", "being", "will", "would", "could", "should",
    "can", "not", "but", "you", "your", "our", "they", "their", "them", "its",
    "into", "about", "after", "before", "when", "where", "what", "which", "who",
    "how", "why", "all", "any", "more", "than", "then", "also", "just", "only",
    "please", "need", "want", "still", "very", "now", "here", "there", "per",
}


def _tokenize(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]{2,}", text.lower())
        if token not in STOPWORDS
    }


def _new_event(event_type: str, actor: str, detail: str, now: datetime) -> TicketEvent:
    return TicketEvent(
        id=f"evt_{uuid4().hex[:10]}",
        event_type=event_type,
        actor=actor,
        detail=detail,
        created_at=now,
    )


class WorkflowService:
    """Triage tickets with a live model, CrewAI, or keyword rules."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.ai = AITriage(settings)

    @property
    def mode(self) -> str:
        if not self.settings.demo_mode and self.settings.gemini_api_key:
            return "CrewAI"
        return "AI" if self.ai.enabled else "Demo"

    @property
    def engine_label(self) -> str:
        return {"CrewAI": "CrewAI", "AI": self.ai.model, "Demo": "Deterministic"}[self.mode]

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
            events=[
                _new_event(
                    "ticket_created",
                    payload.customer_name,
                    f"Submitted via {payload.channel}",
                    now,
                )
            ],
        )

    def analyze(
        self,
        ticket: Ticket,
        articles: list[KnowledgeArticle] | None = None,
        status_override: str | None = None,
    ) -> Ticket:
        """Analyze one ticket. A person still approves the reply."""
        kb_articles = (
            articles
            if articles is not None
            else [KnowledgeArticle(**item) for item in KNOWLEDGE_ARTICLES]
        )
        if self.mode == "CrewAI":
            try:
                from app.services.crewai_adapter import run_crewai_workflow

                return run_crewai_workflow(ticket, self.settings, kb_articles)
            except Exception:
                if not self.settings.fallback_on_ai_error:
                    raise

        if self.mode == "AI":
            try:
                return self._run_ai_workflow(ticket, kb_articles)
            except TriageUnavailable as error:
                if not self.settings.fallback_on_ai_error:
                    raise
                return self._run_deterministic_workflow(ticket, kb_articles, ai_error=str(error))

        return self._run_deterministic_workflow(
            ticket, kb_articles, status_override=status_override
        )

    def _run_deterministic_workflow(
        self,
        ticket: Ticket,
        articles: list[KnowledgeArticle],
        status_override: str | None = None,
        ai_error: str | None = None,
    ) -> Ticket:
        full_text = f"{ticket.subject} {ticket.message}".lower()

        # Stage 1: Triage
        t1 = perf_counter()
        category, keyword_hits = self._classify(full_text)
        sentiment = self._sentiment(full_text)
        priority = self._priority(full_text, category, sentiment)
        triage_ms = round((perf_counter() - t1) * 1000)

        # Stage 2: Lexical Knowledge Retrieval
        t2 = perf_counter()
        article, excerpt, relevance, overlap = self._retrieve_article(
            ticket, category, keyword_hits, articles
        )
        if article is not None and relevance < MIN_POLICY_MATCH:
            article = None
        needs_policy_review = article is None
        if keyword_hits == 0 and article is not None:
            category = article.category
        kb_ms = round((perf_counter() - t2) * 1000)

        # Stage 3: Context-Aware Drafting
        t3 = perf_counter()
        delay_risk = any(
            signal in full_text
            for signal in ("delayed", "late", "six days", "6 days", "stalled", "stuck")
        )
        escalation_needed = (
            priority == "Urgent"
            or category in {"Technical Bug"}
            or (
                priority == "High"
                and category in {"Delivery Issue", "Payment Issue", "Account Access"}
            )
            or (category == "Refund Request" and delay_risk)
        )
        status = status_override or ("Escalated" if escalation_needed else "In Review")
        reply_category = "General Question" if needs_policy_review else category
        draft = self._draft_reply(ticket, reply_category, escalation_needed, article, excerpt)
        draft_ms = round((perf_counter() - t3) * 1000)

        # Stage 4: Quality & Safety Review
        t4 = perf_counter()
        final = self._polish_reply(draft, reply_category)
        quality_review = self._review(
            final, ticket, [article] if article else [], needs_policy_review
        )
        qa_ms = round((perf_counter() - t4) * 1000)

        # Stage 5: Decision Routing
        t5 = perf_counter()
        next_action = self._next_action(category, escalation_needed, status)
        if needs_policy_review and status == "In Review":
            next_action = "Confirm the applicable policy or ask for details before approving the reply"
        decision_ms = round((perf_counter() - t5) * 1000)

        knowledge_match = (
            KnowledgeMatch(
                article_id=article.id,
                title=article.title,
                excerpt=excerpt,
                score=overlap,
                section=article.category,
            )
            if article
            else None
        )

        steps = [
            AgentStep(
                name="Triage",
                role="Keyword rules",
                summary=f"Classified as {category}; {priority.lower()} priority with {sentiment.lower()} sentiment.",
                duration_ms=triage_ms,
            ),
            AgentStep(
                name="Policy lookup",
                role="Keyword overlap",
                summary=(
                    f"Matched {article.id} ({article.title}). It shares {overlap}% of the ticket's words."
                    if article
                    else "No policy met the match threshold; a reviewer should confirm the applicable policy."
                ),
                duration_ms=kb_ms,
            ),
            AgentStep(
                name="Draft reply",
                role="Reply template",
                summary=(
                    "Filled the general acknowledgment template."
                    if needs_policy_review
                    else f"Filled the {category.lower()} template."
                ),
                duration_ms=draft_ms,
            ),
            AgentStep(
                name="Reply checks",
                role="Wording checks",
                summary=quality_review.notes,
                duration_ms=qa_ms,
            ),
            AgentStep(
                name="Routing",
                role="Routing rules",
                summary=f"Recommended: {next_action}",
                duration_ms=decision_ms,
            ),
        ]

        now = datetime.now(timezone.utc)
        total_ms = sum(step.duration_ms for step in steps)
        existing_events = list(ticket.events)
        match_label = f"matched {article.id}" if article else "no strong policy match"
        existing_events.append(
            _new_event(
                "pipeline_completed",
                "ResolveAI Engine",
                (f"AI triage was skipped because {ai_error}. " if ai_error else "")
                + f"Keyword rules finished in {total_ms} ms · {match_label}",
                now,
            )
        )

        tags = [category, sentiment, "Escalated" if escalation_needed else "Standard"]
        if article:
            tags.append(article.id)

        return ticket.model_copy(
            update={
                "category": category,
                "priority": priority,
                "sentiment": sentiment,
                "status": status,
                "confidence": None,
                "escalation_needed": escalation_needed,
                "suggested_next_action": next_action,
                "reasoning_summary": self._reasoning(
                    category, priority, sentiment, article.id if article else None
                ),
                "knowledge_match": knowledge_match,
                "draft_response": draft,
                "final_response": final,
                "quality_review": quality_review,
                "agent_steps": steps,
                "tags": tags,
                "engine_mode": "Rules fallback" if ai_error else "Deterministic",
                "events": existing_events,
                "updated_at": now,
            }
        )

    def _run_ai_workflow(self, ticket: Ticket, articles: list[KnowledgeArticle]) -> Ticket:
        """Let the model propose, then check its citation and wording before routing."""
        started = perf_counter()
        ranked = sorted(
            articles,
            key=lambda article: self._relevance(ticket, "", article),
            reverse=True,
        )
        policies = ranked[:MAX_POLICIES]
        lookup_ms = round((perf_counter() - started) * 1000)

        result: TriageResult = self.ai.run(ticket, policies)
        output = result.output

        started = perf_counter()
        policy = cited_policy(output, policies)
        citation_ms = round((perf_counter() - started) * 1000)
        started = perf_counter()
        review = self._review(output.reply, ticket, policies, needs_policy=policy is None)
        checks_ms = round((perf_counter() - started) * 1000)

        failed_checks = review.score < 100
        escalate = (
            output.escalate or output.priority == "Urgent" or policy is None or failed_checks
        )
        status = "Escalated" if escalate else "In Review"
        if policy is None:
            citation = "No policy quote could be verified, so a person should confirm the policy."
        else:
            citation = f"The quote from {policy.id} appears word for word in the policy."

        steps = [
            AgentStep(
                name="Policy lookup",
                role="Keyword ranking",
                summary=f"Sent {len(policies)} of {len(articles)} policies to the model.",
                duration_ms=lookup_ms,
            ),
            AgentStep(
                name="Triage and draft",
                role=result.model,
                summary=(
                    f"Classified as {output.category}, {output.priority.lower()} priority, and "
                    f"wrote the reply in one call ({result.input_tokens} tokens in, "
                    f"{result.output_tokens} out)."
                ),
                duration_ms=result.latency_ms,
            ),
            AgentStep(
                name="Citation check",
                role="Exact quote match",
                summary=citation,
                duration_ms=citation_ms,
            ),
            AgentStep(
                name="Reply checks",
                role="Wording checks",
                summary=review.notes,
                duration_ms=checks_ms,
            ),
            AgentStep(
                name="Routing",
                role="Model advice and routing rules",
                summary=(
                    "Escalated to a specialist." if escalate else "Sent to the standard review queue."
                ),
                duration_ms=0,
            ),
        ]
        now = datetime.now(timezone.utc)
        tags = [output.category, output.sentiment, "Escalated" if escalate else "Standard"]
        if policy:
            tags.append(policy.id)
        return ticket.model_copy(
            update={
                "category": output.category,
                "priority": output.priority,
                "sentiment": output.sentiment,
                "status": status,
                "confidence": None,
                "escalation_needed": escalate,
                "suggested_next_action": output.next_action,
                "reasoning_summary": output.reasoning,
                "knowledge_match": (
                    KnowledgeMatch(
                        article_id=policy.id,
                        title=policy.title,
                        excerpt=output.policy_quote.strip(" \"“”"),
                        section=policy.category,
                    )
                    if policy
                    else None
                ),
                "draft_response": output.reply,
                "final_response": output.reply,
                "quality_review": review,
                "agent_steps": steps,
                "tags": tags,
                "engine_mode": result.model,
                "events": [
                    *ticket.events,
                    _new_event(
                        "pipeline_completed",
                        result.model,
                        f"AI triage finished in {result.latency_ms} ms · "
                        + (f"cited {policy.id}" if policy else "no verified policy"),
                        now,
                    ),
                ],
                "updated_at": now,
            }
        )

    @staticmethod
    def _review(
        reply: str, ticket: Ticket, policies: list[KnowledgeArticle], needs_policy: bool
    ) -> QualityReview:
        results = check_reply(reply, first_name(ticket), policies)
        passed = [label for label, ok in results if ok]
        failed = [label for label, ok in results if not ok]
        notes = f"{len(passed)} of {len(results)} wording checks passed."
        if failed:
            notes += f" Failed: {'; '.join(failed)}."
        if needs_policy:
            notes += " Verify the applicable policy before approving."
        return QualityReview(
            status="Needs review" if failed or needs_policy else "Ready for review",
            score=round(100 * len(passed) / len(results)),
            checks=passed,
            notes=notes,
        )

    @staticmethod
    def _classify(text: str) -> tuple[str, int]:
        scores = [
            (sum(keyword in text for keyword in keywords), category)
            for category, keywords in CATEGORY_RULES
        ]
        best_score, best_category = max(scores, key=lambda item: item[0])
        return (best_category, best_score) if best_score else ("General Question", 0)

    @staticmethod
    def _sentiment(text: str) -> str:
        negative_hits = sum(word in text for word in NEGATIVE_WORDS)
        if negative_hits >= 2:
            return "Negative"
        if negative_hits == 1 or any(
            word in text for word in ("need", "never", "fails", "late", "locked out", "error")
        ):
            return "Frustrated"
        if any(word in text for word in ("thank", "appreciate", "please")):
            return "Positive"
        return "Neutral"

    @staticmethod
    def _priority(text: str, category: str, sentiment: str) -> str:
        if any(word in text for word in URGENT_WORDS) and category in {
            "Technical Bug",
            "Account Access",
            "Damaged Product",
            "Payment Issue",
        }:
            return "Urgent"
        if (
            category == "Technical Bug"
            or "charged" in text
            or "duplicate" in text
            or any(delay in text for delay in ("six days", "6 days", "days late"))
        ):
            return "High"
        if sentiment in {"Frustrated", "Negative"} or category in {
            "Refund Request",
            "Delivery Issue",
        }:
            return "Medium"
        return "Low"

    @staticmethod
    def _retrieve_article(
        ticket: Ticket,
        category: str,
        keyword_hits: int,
        articles: list[KnowledgeArticle],
    ) -> tuple[KnowledgeArticle | None, str, int, int]:
        """Return the best policy, its closest sentence, its relevance, and its word overlap."""
        if not articles:
            return None, "", 0, 0

        query_text = f"{ticket.subject} {ticket.message}"
        query_tokens = _tokenize(query_text)

        best_article = articles[0]
        best_raw_score = -1.0

        for article in articles:
            score = WorkflowService._relevance(ticket, category, article)
            if score > best_raw_score:
                best_raw_score = score
                best_article = article

        # Extract the most relevant sentence from article content
        sentences = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+", best_article.content.strip())
            if s.strip()
        ]
        excerpt = best_article.summary
        best_sent_overlap = 0
        for sentence in sentences:
            overlap = len(query_tokens & _tokenize(sentence))
            if overlap > best_sent_overlap:
                best_sent_overlap = overlap
                excerpt = sentence

        normalized = min(98, max(72, round(72 + best_raw_score * 2.1 + keyword_hits)))
        article_tokens = _tokenize(
            f"{best_article.title} {best_article.category} {best_article.summary} {best_article.content}"
        )
        overlap = round(100 * len(query_tokens & article_tokens) / max(1, len(query_tokens)))
        return best_article, excerpt, normalized, overlap

    @staticmethod
    def _relevance(ticket: Ticket, category: str, article: KnowledgeArticle) -> float:
        query_tokens = _tokenize(f"{ticket.subject} {ticket.message}")
        score = (
            3.0 * len(query_tokens & _tokenize(article.title))
            + 2.5 * len(query_tokens & _tokenize(article.category))
            + 1.8 * len(query_tokens & _tokenize(article.summary))
            + 1.2 * len(query_tokens & _tokenize(article.content))
        )
        return score + 4.0 if article.category.lower() == category.lower() else score

    @staticmethod
    def _reasoning(
        category: str, priority: str, sentiment: str, article_id: str | None
    ) -> str:
        policy_note = (
            f"{article_id} provides the highest-scoring policy match."
            if article_id
            else "No specific policy article matched; standard review guidance applied."
        )
        return (
            f"Message signals align with {category.lower()}. "
            f"Operational impact supports {priority.lower()} priority with {sentiment.lower()} tone. "
            f"{policy_note}"
        )

    @staticmethod
    def _next_action(category: str, escalation_needed: bool, status: str) -> str:
        if status == "Resolved":
            return "Response approved; monitor thread for customer follow-up"
        if escalation_needed:
            team = {
                "Technical Bug": "engineering and billing",
                "Account Access": "account security",
                "Delivery Issue": "shipping operations",
                "Payment Issue": "billing",
                "Refund Request": "refunds and shipping operations",
            }.get(category, "a specialist reviewer")
            return f"Escalate to {team} for operator sign-off before sending"
        return "Review and edit the suggested reply, then approve to send"

    @staticmethod
    def _draft_reply(
        ticket: Ticket,
        category: str,
        escalation_needed: bool,
        article: KnowledgeArticle | None,
        excerpt: str,
    ) -> str:
        first_name = ticket.customer.name.split()[0]
        lower = f"{ticket.subject} {ticket.message}".lower()
        delayed_refund = category == "Refund Request" and any(
            signal in lower for signal in ("delayed", "late", "tracking", "shipment", "delivery")
        )
        unopened_refund = any(word in lower for word in ("unopened", "sealed", "wrong"))

        if delayed_refund:
            opener = "I'm sorry your order is delayed and that you haven't received a clear update."
            action = "We're checking the latest carrier scan and reviewing the refund options available for your order."
        elif category == "Delivery Issue":
            opener = "I'm sorry your shipment is delayed and that tracking has stalled."
            action = "We're initiating a carrier check and reviewing the shipment status with our fulfillment team."
        elif category == "Refund Request":
            opener = "Thanks for reaching out about a return and refund."
            if unopened_refund:
                action = "Items returned unopened within 30 days are eligible for review back to your original payment method. Please confirm your order number if it isn't already attached."
            else:
                action = "We're reviewing your order eligibility under our return policy and will route any approved refund back to your original payment method."
        elif category == "Account Access":
            opener = "I'm sorry the reset email hasn't reached you and that you're locked out."
            action = "Please check spam or junk, verify you're using your primary account email, wait ten minutes, and try once more while we check delivery logs."
        elif category in {"Technical Bug", "Payment Issue"}:
            has_billing_signal = any(
                word in lower
                for word in ("checkout", "payment", "charge", "charged", "card", "billing", "invoice")
            )
            if has_billing_signal:
                opener = "I'm sorry you ran into an error during checkout and saw unexpected payment activity."
                action = "We're tracing the transaction logs and having billing inspect the payment state."
            else:
                opener = "I'm sorry you're experiencing this technical error."
                action = (
                    f"We've routed the diagnostics to engineering. Per our {article.title}: {excerpt}"
                    if article
                    else "We've routed the diagnostics to engineering and are investigating the root cause."
                )
        elif category == "Damaged Product":
            opener = "I'm sorry your order arrived damaged."
            action = "Please keep the original packaging and share photos of the damage if you haven't already so we can arrange a replacement or refund."
        elif category == "Pricing Question":
            opener = "Thanks for reaching out about our plans and team options."
            if any(word in lower for word in ("seat", "team", "enterprise", "billing")):
                action = "A specialist is reviewing your team requirements to confirm exact plan features and billing terms without guesswork."
            else:
                action = "We're reviewing your plan question against our current tier documentation and will confirm the exact details."
        else:
            opener = "Thanks for contacting support."
            action = (
                f"Based on our policy ({article.title}): {excerpt}"
                if article
                else "We're reviewing the details you shared and preparing the next steps."
            )

        reference = (
            f" Reference {ticket.reference_id} is attached to this review."
            if ticket.reference_id
            else ""
        )
        escalation = (
            "\n\nI've flagged this case for specialist review before finalizing the resolution."
            if escalation_needed
            else ""
        )
        return f"Hi {first_name},\n\n{opener} {action}{reference}{escalation}\n\nBest,\nSupport Team"

    @staticmethod
    def _polish_reply(draft: str, category: str) -> str:
        lower_draft = draft.lower()
        if category == "Technical Bug" and any(
            word in lower_draft for word in ("payment", "checkout", "billing", "charge")
        ):
            guardrail = "Please do not retry payment while the transaction state is being verified."
        elif category == "Technical Bug":
            guardrail = "We'll share verified diagnostic findings once engineering confirms the root cause."
        else:
            guardrail = {
                "Delivery Issue": "We won't promise a new delivery date until the carrier scan is confirmed.",
                "Payment Issue": "Please do not retry payment while the billing review is active.",
                "Account Access": "For your security, please never reply with your password or verification codes.",
            }.get(
                category,
                "We'll confirm the verified next step as soon as review is complete.",
            )

        return draft.replace("\n\nBest,", f"\n\n{guardrail}\n\nBest,")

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
                reference_id=row.get("reference_id"),
                assignee=row.get("assignee"),
                created_at=created,
                updated_at=created,
                events=[
                    _new_event(
                        "ticket_created",
                        row["customer_name"],
                        f"Submitted via {row['channel']}",
                        created,
                    )
                ],
            )
            analyzed = self._run_deterministic_workflow(
                ticket,
                [KnowledgeArticle(**item) for item in KNOWLEDGE_ARTICLES],
                status_override=row["status"],
            )
            if row["status"] == "Resolved":
                analyzed = analyzed.model_copy(
                    update={
                        "approved_at": created,
                        "approved_by": row.get("assignee") or "Maya Lin",
                    }
                )
            results.append(analyzed)
        return results
