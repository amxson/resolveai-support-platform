"""API models shared by ticket, workflow, knowledge base, and analytics endpoints."""

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class TicketStatus(str, Enum):
    NEW = "New"
    IN_REVIEW = "In Review"
    ESCALATED = "Escalated"
    RESOLVED = "Resolved"


class Priority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    URGENT = "Urgent"


class Sentiment(str, Enum):
    POSITIVE = "Positive"
    NEUTRAL = "Neutral"
    FRUSTRATED = "Frustrated"
    NEGATIVE = "Negative"


class AgentStep(BaseModel):
    name: str
    role: str
    status: str = "Completed"
    summary: str
    # None when the stage does not produce a score of its own.
    confidence: int | None = Field(default=None, ge=0, le=100)
    duration_ms: int = Field(ge=0)


class Customer(BaseModel):
    name: str
    email: EmailStr
    plan: str = "Starter"
    initials: str


class KnowledgeMatch(BaseModel):
    article_id: str
    title: str
    excerpt: str
    # Keyword relevance from the rules engine. None when the model chose the policy.
    score: int | None = Field(default=None, ge=0, le=100)
    section: str


class QualityReview(BaseModel):
    status: str
    score: int = Field(ge=0, le=100)
    checks: list[str]
    notes: str


class TicketNote(BaseModel):
    id: str
    author: str
    body: str
    created_at: datetime


class TicketEvent(BaseModel):
    id: str
    event_type: str
    actor: str
    detail: str
    created_at: datetime


class TicketCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    subject: str = Field(min_length=4, max_length=140)
    message: str = Field(min_length=10, max_length=5000)
    customer_name: str = Field(min_length=2, max_length=100)
    customer_email: EmailStr
    channel: Literal["Email", "Chat", "Web Form"] = "Email"
    reference_id: str | None = Field(default=None, max_length=80)


class TicketUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, use_enum_values=True)

    status: TicketStatus | None = None
    priority: Priority | None = None
    assignee: str | None = Field(default=None, max_length=80)
    final_response: str | None = Field(default=None, max_length=8000)
    escalation_needed: bool | None = None
    actor: str = Field(default="Maya Lin", min_length=2, max_length=80)


class TicketApproveRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    final_response: str | None = Field(default=None, max_length=8000)
    actor: str = Field(default="Maya Lin", min_length=2, max_length=80)


class TicketNoteCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    author: str = Field(min_length=2, max_length=80)
    body: str = Field(min_length=2, max_length=2000)


class Ticket(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str
    subject: str
    message: str
    customer: Customer
    channel: str = "Email"
    reference_id: str | None = None
    created_at: datetime
    updated_at: datetime
    category: str = "Unclassified"
    priority: Priority = Priority.MEDIUM
    sentiment: Sentiment = Sentiment.NEUTRAL
    status: TicketStatus = TicketStatus.NEW
    confidence: int | None = Field(default=None, ge=0, le=100)
    escalation_needed: bool = False
    suggested_next_action: str = "Run automated triage"
    reasoning_summary: str = "Pending automated multi-stage triage."
    knowledge_match: KnowledgeMatch | None = None
    draft_response: str = ""
    final_response: str = ""
    quality_review: QualityReview | None = None
    agent_steps: list[AgentStep] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    assignee: str | None = None
    approved_at: datetime | None = None
    approved_by: str | None = None
    engine_mode: str = "Deterministic"
    notes: list[TicketNote] = Field(default_factory=list)
    events: list[TicketEvent] = Field(default_factory=list)
    customer_ticket_count: int = 1


class TicketList(BaseModel):
    items: list[Ticket]
    total: int


class KnowledgeArticle(BaseModel):
    id: str
    title: str
    category: str
    summary: str
    content: str
    updated_at: str
    usage_count: int = 0


class KnowledgeArticleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=160)
    category: str = Field(min_length=2, max_length=60)
    summary: str = Field(min_length=5, max_length=300)
    content: str = Field(min_length=10, max_length=10000)


class KnowledgeArticleUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=3, max_length=160)
    category: str | None = Field(default=None, min_length=2, max_length=60)
    summary: str | None = Field(default=None, min_length=5, max_length=300)
    content: str | None = Field(default=None, min_length=10, max_length=10000)


class StageMetric(BaseModel):
    stage: str
    avg_confidence: int | None = None
    avg_duration_ms: int
    runs: int


class Analytics(BaseModel):
    total_tickets: int
    open_tickets: int = 0
    urgent_tickets: int
    resolved_tickets: int
    approved_tickets: int = 0
    average_confidence: int | None = None
    resolution_rate: int
    escalation_rate: int = 0
    policy_coverage_rate: int = 100
    average_first_response_minutes: int
    engine_mode: str = "Deterministic"
    by_status: dict[str, int]
    by_priority: dict[str, int]
    by_category: dict[str, int]
    weekly_volume: list[dict[str, int | str]]
    stage_metrics: list[StageMetric] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    mode: str
    version: str
    ai_provider_configured: bool
    message: str
    storage: str = "sqlite"
    ticket_count: int = 0
    max_tickets: int = 500
    writes_per_minute: int = 30
    max_concurrency: int = 2
    knowledge_articles: int = 0
