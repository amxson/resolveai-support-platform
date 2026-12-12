"""Optional five-agent CrewAI execution adapter used when CrewAI mode is enabled."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import re
from time import perf_counter
from uuid import uuid4

from app.config import Settings
from app.data import KNOWLEDGE_ARTICLES
from app.models import (
    AgentStep,
    KnowledgeArticle,
    KnowledgeMatch,
    QualityReview,
    Ticket,
    TicketEvent,
)


def _extract_json(raw: str) -> dict:
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not match:
        raise ValueError("CrewAI result did not contain a JSON object")
    return json.loads(match.group(0))


def run_crewai_workflow(
    ticket: Ticket,
    settings: Settings,
    articles: list[KnowledgeArticle] | None = None,
) -> Ticket:
    """Run a 5-agent CrewAI sequence and normalize its structured output."""
    from crewai import Agent, Crew, LLM, Process, Task

    started = perf_counter()
    kb_articles = (
        articles
        if articles is not None
        else [KnowledgeArticle(**item) for item in KNOWLEDGE_ARTICLES]
    )

    llm = LLM(
        model=settings.gemini_model,
        api_key=settings.gemini_api_key,
        temperature=0.2,
        max_tokens=2500,
        timeout=30,
        max_retries=1,
    )
    roles = [
        (
            "Triage Agent",
            "Classify category, priority, urgency, and sentiment.",
            "Senior support triage specialist trained to assess urgency, business impact, and customer sentiment accurately.",
        ),
        (
            "Knowledge Base Agent",
            "Select the most relevant policy article from the provided index.",
            "Policy retrieval specialist who grounds every support response in verified knowledge base clauses.",
        ),
        (
            "Response Writer Agent",
            "Draft an empathetic and policy-grounded response.",
            "Customer communications specialist focused on clear, empathetic, accurate replies.",
        ),
        (
            "Quality Review Agent",
            "Check tone, safety, accuracy, and unsupported promises.",
            "Quality assurance reviewer who prevents unverified SLA promises or unsafe security requests.",
        ),
        (
            "Decision Agent",
            "Choose escalation, status, confidence, and the final next action.",
            "Support operations lead responsible for routing decisions and human-in-the-loop escalation.",
        ),
    ]
    agents = [
        Agent(
            role=role,
            goal=goal,
            backstory=backstory,
            llm=llm,
            allow_delegation=False,
            verbose=False,
        )
        for role, goal, backstory in roles
    ]
    policy_context = json.dumps(
        [article.model_dump() for article in kb_articles], ensure_ascii=False
    )
    tasks: list[Task] = []
    instructions = [
        f"Analyze ticket {ticket.id} ({ticket.subject}): {ticket.message}",
        f"Use this policy knowledge index: {policy_context}",
        "Draft a helpful reply based on the prior outputs. Do not invent policy or resolution times.",
        "Review the draft and correct it. Preserve human approval before sending.",
        (
            "Return only JSON with keys: category, priority, sentiment, status, confidence, "
            "escalation_needed, suggested_next_action, reasoning_summary, article_id, article_title, "
            "article_excerpt, article_score, draft_response, final_response, quality_score, quality_notes."
        ),
    ]
    for index, (agent, description) in enumerate(zip(agents, instructions)):
        tasks.append(
            Task(
                description=description,
                expected_output=(
                    "A concise stage result." if index < 4 else "One valid JSON object."
                ),
                agent=agent,
                context=tasks.copy(),
            )
        )
    result = Crew(
        agents=agents, tasks=tasks, process=Process.sequential, verbose=False
    ).kickoff()
    total_ms = max(1, round((perf_counter() - started) * 1000))
    stage_ms = max(1, round(total_ms / len(roles)))

    payload = _extract_json(str(getattr(result, "raw", result)))
    confidence = max(0, min(100, int(payload.get("confidence", 85))))
    article_score = max(0, min(100, int(payload.get("article_score", confidence))))
    quality_score = max(0, min(100, int(payload.get("quality_score", confidence))))
    steps = [
        AgentStep(
            name=role,
            role=goal,
            summary="Completed by the CrewAI/Gemini pipeline.",
            confidence=confidence,
            duration_ms=stage_ms,
        )
        for role, goal, _ in roles
    ]
    now = datetime.now(timezone.utc)
    existing_events = list(ticket.events)
    existing_events.append(
        TicketEvent(
            id=f"evt_{uuid4().hex[:10]}",
            event_type="pipeline_completed",
            actor="CrewAI / Gemini",
            detail=f"5-agent CrewAI execution finished in {total_ms} ms",
            created_at=now,
        )
    )

    result_dict = ticket.model_dump()
    result_dict.update(
        {
            "category": payload.get("category", "General Question"),
            "priority": payload.get("priority", "Medium"),
            "sentiment": payload.get("sentiment", "Neutral"),
            "status": payload.get("status", "In Review"),
            "confidence": confidence,
            "escalation_needed": payload.get("escalation_needed", False),
            "suggested_next_action": payload.get(
                "suggested_next_action", "Human review"
            ),
            "reasoning_summary": payload.get(
                "reasoning_summary", "CrewAI analysis completed."
            ),
            "knowledge_match": KnowledgeMatch(
                article_id=payload.get("article_id", "KB-006"),
                title=payload.get("article_title", "General support guidance"),
                excerpt=payload.get(
                    "article_excerpt", "Review applicable support guidance."
                ),
                score=article_score,
                section=payload.get("category", "General Question"),
            ),
            "draft_response": payload.get("draft_response", ""),
            "final_response": payload.get("final_response", ""),
            "quality_review": QualityReview(
                status="Reviewed by CrewAI",
                score=quality_score,
                checks=[
                    "Tone",
                    "Policy alignment",
                    "Unsupported promises",
                    "Next action",
                ],
                notes=payload.get("quality_notes", "Review completed."),
            ),
            "agent_steps": steps,
            "engine_mode": "CrewAI",
            "events": existing_events,
            "updated_at": now,
        }
    )
    # Model copy bypasses validation; provider output must satisfy the API schema.
    validated = Ticket.model_validate(result_dict)
    if validated.status == "Resolved":
        validated.status = "In Review"
    return validated
