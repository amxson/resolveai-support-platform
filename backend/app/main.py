"""FastAPI entry point for ResolveAI Support Platform."""

from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
import hmac
import inspect
import logging
from threading import BoundedSemaphore, Lock
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.data import DEMO_TICKETS, KNOWLEDGE_ARTICLES
from app.models import (
    Analytics,
    HealthResponse,
    KnowledgeArticle,
    KnowledgeArticleCreate,
    KnowledgeArticleUpdate,
    StageMetric,
    Ticket,
    TicketApproveRequest,
    TicketCreate,
    TicketEvent,
    TicketList,
    TicketNote,
    TicketNoteCreate,
    TicketUpdate,
)
from app.services.store import StaleTicketError, StoreFullError, TicketStore
from app.services.workflow import WorkflowService

settings = get_settings()
workflow = WorkflowService(settings)
store = TicketStore(
    workflow.build_demo_tickets(DEMO_TICKETS),
    settings.max_tickets,
    db_path=settings.database_path,
    articles=[KnowledgeArticle(**article) for article in KNOWLEDGE_ARTICLES],
)
request_store: ContextVar[TicketStore | None] = ContextVar("request_store", default=None)


def get_store() -> TicketStore:
    return request_store.get() or store


write_times = deque()
write_lock = Lock()
MAX_CONCURRENCY = 2
analysis_slots = BoundedSemaphore(MAX_CONCURRENCY)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Multi-agent customer support operations API with SQLite persistence, "
        "grounded knowledge-base retrieval, human approval workflows, and concurrency guardrails."
    ),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(StoreFullError)
async def store_full(request: Request, error: StoreFullError):
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Ticket storage capacity reached. Increase MAX_TICKETS or archive older records."
        },
    )


def guard_write(authorization: str | None = Header(default=None)) -> None:
    # Require an operator bearer token when CrewAI mode or API_TOKEN is configured.
    if workflow.mode == "CrewAI" or settings.api_token:
        expected = f"Bearer {settings.api_token}"
        if not settings.api_token or not hmac.compare_digest(
            (authorization or "").encode(), expected.encode()
        ):
            raise HTTPException(
                status_code=401,
                detail="Operator authentication required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
    with write_lock:
        now = monotonic_now()
        while write_times and write_times[0] <= now - 60:
            write_times.popleft()
        if len(write_times) >= settings.writes_per_minute:
            raise HTTPException(
                status_code=429,
                detail="Write rate limit reached. Retry after the window resets.",
                headers={"Retry-After": "60"},
            )
        write_times.append(now)


def monotonic_now() -> float:
    from time import monotonic

    return monotonic()


@contextmanager
def analysis_slot():
    if not analysis_slots.acquire(blocking=False):
        raise HTTPException(
            status_code=503, detail="Analysis capacity is busy. Try again shortly."
        )
    try:
        yield
    finally:
        analysis_slots.release()


def analyze_safely(ticket: Ticket) -> Ticket:
    with analysis_slot():
        try:
            params = inspect.signature(workflow.analyze).parameters
            if "articles" in params:
                return workflow.analyze(ticket, articles=get_store().list_articles())
            return workflow.analyze(ticket)
        except Exception as error:
            logger.warning("Ticket analysis failed (%s)", type(error).__name__)
            raise HTTPException(
                status_code=502, detail="Analysis service unavailable. Try again later."
            ) from error


def _average(scores: list[int | None]) -> int | None:
    """Average the scores that exist. Model-triaged tickets have none."""
    known = [score for score in scores if score is not None]
    return round(sum(known) / len(known)) if known else None


def _enrich_customer_counts(tickets: list[Ticket]) -> list[Ticket]:
    counts = Counter(str(t.customer.email).lower() for t in tickets)
    return [
        t.model_copy(
            update={"customer_ticket_count": counts.get(str(t.customer.email).lower(), 1)}
        )
        for t in tickets
    ]


def require_ticket(ticket_id: str) -> Ticket:
    ticket = get_store().get(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} was not found")
    count = get_store().count_by_customer(str(ticket.customer.email))
    return ticket.model_copy(update={"customer_ticket_count": max(1, count)})


def _record_kb_hit(ticket: Ticket) -> None:
    if ticket.knowledge_match and ticket.knowledge_match.article_id:
        get_store().increment_article_usage(ticket.knowledge_match.article_id)


@app.exception_handler(StaleTicketError)
async def stale_ticket(request: Request, error: StaleTicketError):
    return JSONResponse(
        status_code=409,
        content={"detail": "Another action updated this ticket. Reload and try again."},
    )


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        mode=workflow.mode,
        version=settings.app_version,
        ai_provider_configured=bool(settings.gemini_api_key) or workflow.ai.enabled,
        message={
            "Demo": "Keyword rules are active. No AI model is configured.",
            "AI": f"{workflow.ai.model} triages new tickets. Keyword rules take over if it is unavailable.",
            "CrewAI": "CrewAI pipeline active with Gemini provider and SQLite persistence.",
        }[workflow.mode],
        storage=get_store().storage_kind,
        ticket_count=get_store().count(),
        max_tickets=get_store().max_tickets,
        writes_per_minute=settings.writes_per_minute,
        max_concurrency=MAX_CONCURRENCY,
        knowledge_articles=len(get_store().list_articles()),
    )


@app.get("/tickets", response_model=TicketList)
def list_tickets(
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    category: str | None = Query(default=None),
    assignee: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> TicketList:
    tickets = _enrich_customer_counts(get_store().list())
    if status:
        tickets = [t for t in tickets if t.status.lower() == status.lower()]
    if priority:
        tickets = [t for t in tickets if t.priority.lower() == priority.lower()]
    if category:
        tickets = [t for t in tickets if t.category.lower() == category.lower()]
    if assignee:
        tickets = [
            t
            for t in tickets
            if (t.assignee or "").lower() == assignee.lower()
        ]
    if q:
        needle = q.lower().strip()
        tickets = [
            t
            for t in tickets
            if needle
            in f"{t.id} {t.subject} {t.message} {t.customer.name} {t.category} {t.assignee or ''}".lower()
        ]
    return TicketList(items=tickets, total=len(tickets))


@app.post(
    "/tickets",
    response_model=Ticket,
    status_code=201,
    dependencies=[Depends(guard_write)],
)
def create_ticket(payload: TicketCreate) -> Ticket:
    get_store().ensure_capacity()
    ticket = workflow.create_ticket(get_store().next_id(), payload)
    analyzed = analyze_safely(ticket)
    saved = get_store().save(analyzed)
    _record_kb_hit(saved)
    count = get_store().count_by_customer(str(saved.customer.email))
    return saved.model_copy(update={"customer_ticket_count": max(1, count)})


@app.get("/tickets/{ticket_id}", response_model=Ticket)
def get_ticket(ticket_id: str) -> Ticket:
    return require_ticket(ticket_id)


@app.patch(
    "/tickets/{ticket_id}",
    response_model=Ticket,
    dependencies=[Depends(guard_write)],
)
def update_ticket(ticket_id: str, payload: TicketUpdate) -> Ticket:
    ticket = require_ticket(ticket_id)
    now = datetime.now(timezone.utc)
    events = list(ticket.events)
    updates: dict[str, object] = {"updated_at": now}

    if payload.status is not None and payload.status != ticket.status:
        updates["status"] = payload.status
        events.append(
            TicketEvent(
                id=f"evt_{uuid4().hex[:10]}",
                event_type="status_changed",
                actor=payload.actor,
                detail=f"Status changed from {ticket.status} to {payload.status}",
                created_at=now,
            )
        )
    if payload.priority is not None and payload.priority != ticket.priority:
        updates["priority"] = payload.priority
        events.append(
            TicketEvent(
                id=f"evt_{uuid4().hex[:10]}",
                event_type="priority_changed",
                actor=payload.actor,
                detail=f"Priority changed from {ticket.priority} to {payload.priority}",
                created_at=now,
            )
        )
    if payload.assignee is not None and payload.assignee != ticket.assignee:
        clean_assignee = payload.assignee.strip() or None
        updates["assignee"] = clean_assignee
        events.append(
            TicketEvent(
                id=f"evt_{uuid4().hex[:10]}",
                event_type="assigned",
                actor=payload.actor,
                detail=(
                    f"Assigned to {clean_assignee}"
                    if clean_assignee
                    else "Cleared assignee"
                ),
                created_at=now,
            )
        )
    if payload.escalation_needed is not None and payload.escalation_needed != ticket.escalation_needed:
        updates["escalation_needed"] = payload.escalation_needed
        events.append(
            TicketEvent(
                id=f"evt_{uuid4().hex[:10]}",
                event_type="escalation_updated",
                actor=payload.actor,
                detail=(
                    "Escalated for specialist review"
                    if payload.escalation_needed
                    else "Cleared escalation flag"
                ),
                created_at=now,
            )
        )
    if payload.final_response is not None and payload.final_response != ticket.final_response:
        updates["final_response"] = payload.final_response
        updates["approved_at"] = None
        updates["approved_by"] = None
        events.append(
            TicketEvent(
                id=f"evt_{uuid4().hex[:10]}",
                event_type="draft_edited",
                actor=payload.actor,
                detail="Edited customer reply draft",
                created_at=now,
            )
        )

    updates["events"] = events
    updated = ticket.model_copy(update=updates)
    saved = get_store().replace(ticket, updated)
    return saved.model_copy(update={"customer_ticket_count": ticket.customer_ticket_count})


@app.post(
    "/tickets/{ticket_id}/approve",
    response_model=Ticket,
    dependencies=[Depends(guard_write)],
)
def approve_ticket(
    ticket_id: str, payload: TicketApproveRequest | None = None
) -> Ticket:
    ticket = require_ticket(ticket_id)
    now = datetime.now(timezone.utc)
    actor = payload.actor if payload else "Maya Lin"
    response_text = (
        payload.final_response
        if payload and payload.final_response is not None
        else ticket.final_response
    )
    if not response_text.strip():
        raise HTTPException(status_code=422, detail="A reply is required before approval.")
    events = list(ticket.events)
    events.append(
        TicketEvent(
            id=f"evt_{uuid4().hex[:10]}",
            event_type="response_approved",
            actor=actor,
            detail=f"Approved final reply and resolved {ticket.id}",
            created_at=now,
        )
    )
    updated = ticket.model_copy(
        update={
            "final_response": response_text,
            "status": "Resolved",
            "escalation_needed": False,
            "approved_at": now,
            "approved_by": actor,
            "suggested_next_action": "Response approved; monitor thread for customer follow-up",
            "events": events,
            "updated_at": now,
        }
    )
    saved = get_store().replace(ticket, updated)
    return saved.model_copy(update={"customer_ticket_count": ticket.customer_ticket_count})


@app.post(
    "/tickets/{ticket_id}/notes",
    response_model=Ticket,
    status_code=201,
    dependencies=[Depends(guard_write)],
)
def add_ticket_note(ticket_id: str, payload: TicketNoteCreate) -> Ticket:
    ticket = require_ticket(ticket_id)
    now = datetime.now(timezone.utc)
    note = TicketNote(
        id=f"note_{uuid4().hex[:10]}",
        author=payload.author,
        body=payload.body,
        created_at=now,
    )
    notes = [*ticket.notes, note]
    events = [
        *ticket.events,
        TicketEvent(
            id=f"evt_{uuid4().hex[:10]}",
            event_type="note_added",
            actor=payload.author,
            detail="Added an internal operator note",
            created_at=now,
        ),
    ]
    saved = get_store().replace(
        ticket,
        ticket.model_copy(update={"notes": notes, "events": events, "updated_at": now})
    )
    return saved.model_copy(update={"customer_ticket_count": ticket.customer_ticket_count})


@app.post(
    "/tickets/{ticket_id}/analyze",
    response_model=Ticket,
    dependencies=[Depends(guard_write)],
)
def analyze_ticket(ticket_id: str) -> Ticket:
    ticket = require_ticket(ticket_id)
    analyzed = analyze_safely(ticket)
    analyzed = analyzed.model_copy(update={"approved_at": None, "approved_by": None})
    saved = get_store().replace(ticket, analyzed)
    _record_kb_hit(saved)
    return saved.model_copy(update={"customer_ticket_count": ticket.customer_ticket_count})


@app.post(
    "/tickets/{ticket_id}/generate-response",
    response_model=Ticket,
    dependencies=[Depends(guard_write)],
)
def generate_response(ticket_id: str) -> Ticket:
    ticket = require_ticket(ticket_id)
    if ticket.final_response:
        return ticket
    saved = get_store().replace(ticket, analyze_safely(ticket))
    _record_kb_hit(saved)
    return saved.model_copy(update={"customer_ticket_count": ticket.customer_ticket_count})


@app.get("/knowledge-base", response_model=list[KnowledgeArticle])
def knowledge_base() -> list[KnowledgeArticle]:
    return get_store().list_articles()


@app.post(
    "/knowledge-base",
    response_model=KnowledgeArticle,
    status_code=201,
    dependencies=[Depends(guard_write)],
)
def create_knowledge_article(payload: KnowledgeArticleCreate) -> KnowledgeArticle:
    return get_store().create_article(payload)


@app.patch(
    "/knowledge-base/{article_id}",
    response_model=KnowledgeArticle,
    dependencies=[Depends(guard_write)],
)
def update_knowledge_article(
    article_id: str, payload: KnowledgeArticleUpdate
) -> KnowledgeArticle:
    updated = get_store().update_article(article_id, payload)
    if not updated:
        raise HTTPException(
            status_code=404, detail=f"Knowledge article {article_id} was not found"
        )
    return updated


@app.delete(
    "/knowledge-base/{article_id}",
    status_code=204,
    dependencies=[Depends(guard_write)],
)
def delete_knowledge_article(article_id: str) -> Response:
    if not get_store().delete_article(article_id):
        raise HTTPException(
            status_code=404, detail=f"Knowledge article {article_id} was not found"
        )
    return Response(status_code=204)


@app.get("/analytics", response_model=Analytics)
def analytics() -> Analytics:
    tickets = get_store().list()
    total = len(tickets)
    by_status = Counter(ticket.status for ticket in tickets)
    by_priority = Counter(ticket.priority for ticket in tickets)
    by_category = Counter(ticket.category for ticket in tickets)
    resolved = by_status.get("Resolved", 0)
    open_tickets = total - resolved
    urgent = sum(ticket.priority in {"High", "Urgent"} for ticket in tickets)
    escalated = sum(bool(ticket.escalation_needed or ticket.status == "Escalated") for ticket in tickets)
    approved = sum(bool(ticket.approved_at) for ticket in tickets)
    covered = sum(bool(ticket.knowledge_match) for ticket in tickets)
    average_confidence = _average([ticket.confidence for ticket in tickets])

    # Dynamic 7-day volume bucketed from ticket.created_at
    today = datetime.now(timezone.utc).date()
    day_buckets = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    counts_by_day: dict[object, list[int]] = {d: [0, 0] for d in day_buckets}
    for ticket in tickets:
        t_day = ticket.created_at.astimezone(timezone.utc).date()
        if t_day in counts_by_day:
            counts_by_day[t_day][0] += 1
            if ticket.status == "Resolved":
                counts_by_day[t_day][1] += 1

    weekly_volume = [
        {
            "day": d.strftime("%a"),
            "tickets": counts_by_day[d][0],
            "resolved": counts_by_day[d][1],
        }
        for d in day_buckets
    ]

    # Dynamic per-stage metrics aggregated across all persisted tickets
    stage_acc: dict[str, dict[str, list[int | None]]] = defaultdict(
        lambda: {"conf": [], "dur": []}
    )
    stage_order: list[str] = []
    for ticket in tickets:
        for step in ticket.agent_steps:
            if step.name not in stage_acc:
                stage_order.append(step.name)
            stage_acc[step.name]["conf"].append(step.confidence)
            stage_acc[step.name]["dur"].append(step.duration_ms)

    stage_metrics = [
        StageMetric(
            stage=name,
            avg_confidence=_average(stage_acc[name]["conf"]),
            avg_duration_ms=round(sum(stage_acc[name]["dur"]) / len(stage_acc[name]["dur"])),
            runs=len(stage_acc[name]["conf"]),
        )
        for name in stage_order
    ]

    return Analytics(
        total_tickets=total,
        open_tickets=open_tickets,
        urgent_tickets=urgent,
        resolved_tickets=resolved,
        approved_tickets=approved,
        average_confidence=average_confidence,
        resolution_rate=round(resolved / max(1, total) * 100),
        escalation_rate=round(escalated / max(1, total) * 100),
        policy_coverage_rate=round(covered / max(1, total) * 100),
        average_first_response_minutes=4 if total else 0,
        engine_mode=workflow.engine_label,
        by_status=dict(by_status),
        by_priority=dict(by_priority),
        by_category=dict(by_category),
        weekly_volume=weekly_volume,
        stage_metrics=stage_metrics,
    )
