"""Live triage tests. The provider is always a local stub."""

import importlib
import json

import httpx
import pytest

from app.config import Settings
from app.data import DEMO_TICKETS, KNOWLEDGE_ARTICLES
from app.models import KnowledgeArticle, TicketCreate
from app.services.ai_triage import (
    AITriage,
    CallBudget,
    TriageUnavailable,
    check_reply,
    client_id,
)
from app.services.workflow import WorkflowService

QUOTE = (
    "When tracking has not updated for more than three business days, offer a carrier check."
)
OUTPUT = {
    "category": "Delivery Issue",
    "priority": "Medium",
    "sentiment": "Frustrated",
    "policy_id": "KB-001",
    "policy_quote": QUOTE,
    "reasoning": "Tracking stalled, and the delivery policy covers it.",
    "escalate": False,
    "next_action": "Open a carrier check, then approve the reply.",
    "reply": "Hi Jordan,\n\nI'm sorry tracking stopped. We can start a carrier check.\n\nSupport Team",
}


def workflow(handler, **settings) -> WorkflowService:
    service = WorkflowService(
        Settings(_env_file=None, triage_openai_api_key="test-only-key", **settings)
    )
    service.ai.transport = httpx.MockTransport(handler)
    return service


def answer(**changes):
    def handler(request: httpx.Request) -> httpx.Response:
        text = json.dumps(OUTPUT | changes)
        return httpx.Response(
            200,
            json={
                "output": [
                    {"type": "reasoning", "summary": []},
                    {"type": "message", "content": [{"type": "output_text", "text": text}]},
                ],
                "usage": {"input_tokens": 900, "output_tokens": 150},
            },
        )

    return handler


def ticket(service: WorkflowService, message="Tracking has not moved for four days."):
    return service.create_ticket(
        "TICK-2000",
        TicketCreate(
            subject="Where is my parcel",
            message=message,
            customer_name="Jordan Lee",
            customer_email="jordan.lee@example.com",
            reference_id="ORD-48291",
        ),
    )


def test_model_output_becomes_the_ticket():
    service = workflow(answer())
    result = service.analyze(ticket(service))
    assert service.mode == "AI"
    assert result.engine_mode == "gpt-6-luna"
    assert (result.category, result.priority, result.status) == (
        "Delivery Issue",
        "Medium",
        "In Review",
    )
    assert result.final_response == OUTPUT["reply"]
    assert result.knowledge_match.article_id == "KB-001"
    assert result.knowledge_match.excerpt == QUOTE
    assert result.knowledge_match.score is None and result.confidence is None
    assert result.quality_review.status == "Ready for review"
    assert "900 tokens in" in result.agent_steps[1].summary


def test_request_keeps_the_key_and_customer_details_out_of_the_prompt():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "test-only-key" not in str(request.url)
        assert request.headers["authorization"] == "Bearer test-only-key"
        body = request.content.decode()
        sent = json.loads(body)
        assert sent["store"] is False
        schema = sent["text"]["format"]["schema"]
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"]) == set(OUTPUT)
        assert "Jordan" in body
        assert not any(value in body for value in ("Lee", "example.com", "ORD-48291"))
        assert len(body) < 25_000
        return answer()(request)

    service = workflow(handler)
    huge = ticket(service).model_copy(update={"message": "x" * 100_000})
    assert service.analyze(huge).engine_mode == "gpt-6-luna"


@pytest.mark.parametrize(
    "changes",
    [
        {"policy_quote": "Every late order gets a full refund and a gift card."},
        {"policy_id": "KB-999"},
        {"policy_id": "", "policy_quote": ""},
    ],
)
def test_unverified_citation_is_dropped_and_escalated(changes):
    service = workflow(answer(**changes))
    result = service.analyze(ticket(service))
    assert result.knowledge_match is None
    assert result.status == "Escalated"
    assert result.quality_review.status == "Needs review"


def test_risky_reply_is_escalated():
    service = workflow(answer(reply="Hi Jordan, your order has been refunded."))
    result = service.analyze(ticket(service))
    assert result.escalation_needed and result.quality_review.score < 100
    assert "Claims no completed action" in result.quality_review.notes


@pytest.mark.parametrize(
    ("reply", "failed"),
    [
        ("Hi Jordan, please send your password.", "Asks for no password"),
        ("Hi Jordan, we've refunded you.", "Claims no completed action"),
        ("Hi Jordan, see https://evil.example/pay.", "Adds no link"),
        ("Hello, we will check.", "Greets"),
        ("Hi Jordan, please never share your password with us.", None),
    ],
)
def test_reply_checks(reply, failed):
    failures = [label for label, ok in check_reply(reply, "Jordan", []) if not ok]
    assert [label.startswith(failed) for label in failures] == [True] if failed else not failures


@pytest.mark.parametrize(
    ("handler", "reason"),
    [
        (lambda request: httpx.Response(429), "limit was reached"),
        (lambda request: httpx.Response(500), "error (500)"),
        (lambda request: httpx.Response(200, json={"output": []}), "unusable answer"),
        (
            lambda request: httpx.Response(
                200,
                json={
                    "output": [
                        {"type": "message", "content": [{"type": "refusal", "refusal": "No"}]}
                    ]
                },
            ),
            "unusable answer",
        ),
        (lambda request: httpx.Response(200, json=[]), "unusable answer"),
        (answer(category="Spam"), "unusable answer"),
    ],
)
def test_provider_failure_uses_labelled_rules(handler, reason):
    service = workflow(handler)
    result = service.analyze(ticket(service))
    assert result.engine_mode == "Rules fallback"
    assert reason in result.events[-1].detail
    assert result.final_response


def test_timeout_uses_labelled_rules():
    def handler(request):
        raise httpx.ReadTimeout("slow")

    service = workflow(handler)
    assert "took too long" in service.analyze(ticket(service)).events[-1].detail


def test_daily_limit_stops_provider_calls():
    calls = []

    def handler(request):
        calls.append(1)
        return answer()(request)

    service = workflow(handler, triage_calls_per_day=1)
    assert service.analyze(ticket(service)).engine_mode == "gpt-6-luna"
    assert service.analyze(ticket(service)).engine_mode == "Rules fallback"
    assert len(calls) == 1


def test_one_client_cannot_use_every_call():
    budget = CallBudget(per_day=10, per_client_hour=2)
    budget.take("a")
    budget.take("a")
    with pytest.raises(TriageUnavailable, match="one visitor"):
        budget.take("a")
    budget.take("b")


def test_no_key_means_rules_and_no_provider_call():
    service = WorkflowService(Settings(_env_file=None, triage_openai_api_key=""))
    assert service.mode == "Demo"
    assert service.analyze(ticket(service)).engine_mode == "Deterministic"


def test_seed_tickets_never_call_the_provider():
    def handler(request):
        raise AssertionError("seed tickets must not cost anything")

    assert len(workflow(handler).build_demo_tickets(DEMO_TICKETS)) == 6


def test_hosted_demo_runs_live_triage_and_limits_each_visitor(monkeypatch):
    demo = importlib.import_module("api.demo")
    service = workflow(answer(), triage_calls_per_client_hour=1)
    monkeypatch.setattr(demo.main, "workflow", service)
    demo.main.write_times.clear()
    request = demo.DemoRequest(
        method="POST",
        path="/tickets",
        payload={
            "subject": "Where is my parcel",
            "message": "Tracking has not moved for four days.",
            "customer_name": "Jordan Lee",
            "customer_email": "jordan.lee@example.com",
        },
    )
    token = client_id.set("203.0.113.5")
    try:
        status, first = demo.run_demo(request)
        _, second = demo.run_demo(request)
        _, snapshot = demo.run_demo(demo.DemoRequest())
    finally:
        client_id.reset(token)
        demo.main.write_times.clear()
    assert status == 200
    assert first["result"]["engine_mode"] == "gpt-6-luna"
    assert second["result"]["engine_mode"] == "Rules fallback"
    assert snapshot["result"]["health"]["mode"] == "AI"


def test_policies_are_capped():
    article = KnowledgeArticle(**KNOWLEDGE_ARTICLES[0])
    many = [article.model_copy(update={"id": f"KB-{n}", "content": "y" * 9000}) for n in range(20)]
    service = workflow(answer())
    prompt = json.loads(AITriage._prompt(ticket(service), many))
    assert len(prompt["policies"]) == 6
    assert all(len(policy["content"]) == 1500 for policy in prompt["policies"])
