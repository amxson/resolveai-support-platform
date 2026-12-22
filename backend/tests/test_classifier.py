"""Regression tests for rules-based classification, confidence, and keyword boundaries."""

from datetime import datetime, timezone

from app.config import Settings
from app.models import Customer, Ticket
from app.services.workflow import CATEGORY_RULES, WorkflowService


def _make_ticket(message: str, subject: str = "Support request") -> Ticket:
    now = datetime.now(timezone.utc)
    return Ticket(
        id="TICK-TEST",
        subject=subject,
        message=message,
        customer=Customer(
            name="Test Customer",
            email="test@example.com",
            initials="TC",
        ),
        created_at=now,
        updated_at=now,
    )


def test_keywords_are_unique_across_categories() -> None:
    seen: dict[str, str] = {}
    for category, keywords in CATEGORY_RULES:
        for keyword in keywords:
            assert keyword not in seen, f"Duplicate keyword {keyword!r} in {category} and {seen[keyword]}"
            seen[keyword] = category


def test_account_access_password_reset_case() -> None:
    service = WorkflowService(Settings(_env_file=None))
    result = service.analyze(
        _make_ticket("I cannot log in, the password reset link is not working")
    )
    assert result.category == "Account Access"
    assert result.confidence <= 95


def test_translate_invoice_is_general_question() -> None:
    service = WorkflowService(Settings(_env_file=None))
    result = service.analyze(_make_ticket("Can you translate the invoice to Amharic?"))
    assert result.category == "General Question"


def test_discard_old_card_details_is_not_payment_issue() -> None:
    service = WorkflowService(Settings(_env_file=None))
    result = service.analyze(_make_ticket("I need to discard my old card details"))
    assert result.category != "Payment Issue"

    with_payment_word = service.analyze(
        _make_ticket("I need to discard my old card details after a payment was charged twice")
    )
    assert with_payment_word.category == "Payment Issue"


def test_opening_hours_has_low_confidence_and_human_review() -> None:
    service = WorkflowService(Settings(_env_file=None))
    result = service.analyze(_make_ticket("what are your opening hours?"))
    assert result.category == "General Question"
    assert result.confidence < 50
    assert result.confidence == 40
    assert result.escalation_needed is True


def test_wrong_colour_is_not_refund_request() -> None:
    service = WorkflowService(Settings(_env_file=None))
    result = service.analyze(_make_ticket("the box was the wrong colour"))
    assert result.category == "General Question"


def test_demo_stage_names_and_real_timings() -> None:
    service = WorkflowService(Settings(_env_file=None))
    result = service.analyze(
        _make_ticket("My package is delayed and tracking stopped updating.")
    )
    assert [step.name for step in result.agent_steps] == [
        "Triage",
        "Policy lookup",
        "Draft reply",
        "Quality check",
        "Routing",
    ]
    assert [step.duration_ms for step in result.agent_steps] != [420, 310, 680, 360, 240]
    assert all(0 <= step.duration_ms < 200 for step in result.agent_steps)
    assert result.knowledge_match is not None
    assert result.knowledge_match.article_id == "KB-001"
    assert 0 < result.knowledge_match.score <= 100


def test_replies_do_not_invent_ticket_details() -> None:
    service = WorkflowService(Settings(_env_file=None))
    bug = service.analyze(_make_ticket("The PDF export shows an error on every page."))
    assert bug.category == "Technical Bug"
    assert "duplicate" not in bug.final_response
    pricing = service.analyze(_make_ticket("Which pricing tier includes audit logs?"))
    assert pricing.category == "Pricing Question"
    assert "12 seats" not in pricing.final_response


def test_quality_check_reports_only_checks_that_ran() -> None:
    ticket = _make_ticket("My package is delayed.")
    good = WorkflowService._check_reply(ticket, "Hi Test,\n\nWe’ll look into it.")
    assert all(passed for _, passed in good)
    bad = dict(WorkflowService._check_reply(ticket, "Hello, we guarantee a refund within 2 days."))
    assert not any(bad.values())


def test_no_article_is_cited_without_a_shared_keyword() -> None:
    service = WorkflowService(Settings(_env_file=None))
    result = service.analyze(_make_ticket("Bonjour, merci beaucoup.", subject="Salut"))
    assert result.knowledge_match is None
