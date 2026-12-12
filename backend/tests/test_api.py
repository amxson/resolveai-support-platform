"""Endpoint and workflow integration tests."""

import importlib

from fastapi.testclient import TestClient
import pytest

from app.services.store import TicketStore

main = importlib.import_module("app.main")
client = TestClient(main.app)


@pytest.fixture(autouse=True)
def isolated_store(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "store",
        TicketStore(main.workflow.build_demo_tickets(main.DEMO_TICKETS)),
    )
    main.write_times.clear()
    yield
    main.write_times.clear()


def test_health_reports_storage_and_guardrails() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "Demo"
    assert payload["ticket_count"] == 6
    assert payload["knowledge_articles"] == 6
    assert payload["max_concurrency"] == 2


def test_ticket_list_contains_seed_data_and_supports_search() -> None:
    response = client.get("/tickets")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 6
    assert all(ticket["engine_mode"] == "Deterministic" for ticket in payload["items"])
    assert all(len(ticket["events"]) >= 2 for ticket in payload["items"])

    filtered = client.get("/tickets", params={"q": "checkout"})
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == "TICK-1028"


def test_create_analyze_update_note_and_approve_ticket() -> None:
    created = client.post(
        "/tickets",
        json={
            "subject": "Cannot access account",
            "message": "I am locked out and the password reset email never arrives.",
            "customer_name": "Jordan Lee",
            "customer_email": "jordan.lee@example.com",
            "channel": "Web Form",
            "reference_id": "ORDER-48291",
        },
    )
    assert created.status_code == 201
    created_payload = created.json()
    ticket_id = created_payload["id"]
    assert created_payload["category"] == "Account Access"
    assert created_payload["confidence"] >= 80
    assert created_payload["reference_id"] == "ORDER-48291"
    assert len(created_payload["agent_steps"]) == 5

    # Patch assignee and priority
    patched = client.patch(
        f"/tickets/{ticket_id}",
        json={"assignee": "Maya Lin", "priority": "Urgent", "actor": "David Park"},
    )
    assert patched.status_code == 200
    patched_payload = patched.json()
    assert patched_payload["assignee"] == "Maya Lin"
    assert patched_payload["priority"] == "Urgent"

    # Add internal note
    noted = client.post(
        f"/tickets/{ticket_id}/notes",
        json={"author": "Maya Lin", "body": "Checked mail relay logs; SPF delivery clean."},
    )
    assert noted.status_code == 201
    assert len(noted.json()["notes"]) == 1
    assert "SPF delivery clean" in noted.json()["notes"][0]["body"]

    # Approve and resolve
    approved = client.post(
        f"/tickets/{ticket_id}/approve",
        json={
            "final_response": "Hi Jordan, we reset your delivery flag and sent a fresh link.",
            "actor": "Maya Lin",
        },
    )
    assert approved.status_code == 200
    approved_payload = approved.json()
    assert approved_payload["status"] == "Resolved"
    assert approved_payload["approved_by"] == "Maya Lin"
    assert approved_payload["approved_at"] is not None
    assert "fresh link" in approved_payload["final_response"]

    # Re-run analysis preserves notes and history
    analyzed = client.post(f"/tickets/{ticket_id}/analyze")
    assert analyzed.status_code == 200
    assert len(analyzed.json()["notes"]) == 1
    assert len(analyzed.json()["agent_steps"]) == 5
    assert analyzed.json()["approved_at"] is None
    assert analyzed.json()["approved_by"] is None


def test_blank_reply_cannot_be_approved_and_edits_clear_approval() -> None:
    ticket = client.get("/tickets").json()["items"][0]
    path = f"/tickets/{ticket['id']}"
    assert client.post(f"{path}/approve", json={"final_response": "  "}).status_code == 422
    approved = client.post(f"{path}/approve", json={"final_response": "We will follow up shortly."})
    assert approved.json()["approved_at"] is not None

    updated = client.patch(path, json={"final_response": "We have updated your support request."})
    assert updated.status_code == 200
    assert updated.json()["approved_at"] is None
    assert updated.json()["approved_by"] is None


def test_knowledge_base_crud_and_grounded_retrieval() -> None:
    created = client.post(
        "/knowledge-base",
        json={
            "title": "SSO SAML certificate rotation",
            "category": "Enterprise SSO",
            "summary": "Steps for customers seeing SAML assertion errors after IdP cert rotation.",
            "content": "Ask the workspace admin to upload the updated X.509 certificate metadata in Settings > SSO. Do not disable MFA globally during rotation.",
        },
    )
    assert created.status_code == 201
    article = created.json()
    article_id = article["id"]

    # Submit a ticket that should retrieve this newly created policy
    ticket_res = client.post(
        "/tickets",
        json={
            "subject": "SAML SSO certificate rotation failing",
            "message": "After our IdP certificate rotation, SAML assertion logins fail for our team.",
            "customer_name": "Elena Rostova",
            "customer_email": "elena@acme.io",
            "channel": "Email",
        },
    )
    assert ticket_res.status_code == 201
    ticket_payload = ticket_res.json()
    assert ticket_payload["knowledge_match"]["article_id"] == article_id
    assert "X.509 certificate" in ticket_payload["knowledge_match"]["excerpt"]
    assert ticket_payload["quality_review"]["status"] == "Passed quality gate"

    # Update and delete article
    updated = client.patch(
        f"/knowledge-base/{article_id}",
        json={"summary": "Updated SAML IdP rotation runbook."},
    )
    assert updated.status_code == 200
    assert updated.json()["summary"] == "Updated SAML IdP rotation runbook."

    deleted = client.delete(f"/knowledge-base/{article_id}")
    assert deleted.status_code == 204
    assert all(item["id"] != article_id for item in client.get("/knowledge-base").json())


def test_weak_policy_match_requires_review_without_citing_unrelated_policy() -> None:
    response = client.post(
        "/tickets",
        json={
            "subject": "Zebra mural",
            "message": "Can you advise on painting the zebra mural?",
            "customer_name": "Demo Reviewer",
            "customer_email": "reviewer@example.com",
            "channel": "Web Form",
        },
    )
    assert response.status_code == 201
    ticket = response.json()
    assert ticket["status"] == "In Review"
    assert ticket["knowledge_match"] is None
    assert ticket["quality_review"]["status"] == "Needs review"
    assert "Policy-grounded facts" not in ticket["quality_review"]["checks"]
    assert "applicable policy" in ticket["suggested_next_action"]
    assert "Based on our policy" not in ticket["final_response"]
    review_queue = client.get("/tickets", params={"status": "In Review"}).json()
    assert ticket["id"] in {item["id"] for item in review_queue["items"]}


def test_filters_and_dynamic_analytics() -> None:
    assert client.get("/tickets", params={"status": "Escalated"}).json()["total"] >= 1
    analytics = client.get("/analytics")
    assert analytics.status_code == 200
    data = analytics.json()
    assert data["total_tickets"] == 6
    assert data["resolved_tickets"] == 3
    assert data["open_tickets"] == 3
    assert len(data["weekly_volume"]) == 7
    assert len(data["stage_metrics"]) == 5
    assert all(metric["runs"] == 6 for metric in data["stage_metrics"])


def test_custom_delayed_order_runs_deterministic_triage() -> None:
    response = client.post(
        "/tickets",
        json={
            "subject": "Delayed order and refund request",
            "message": "My order has been delayed for 6 days and I'm frustrated. I want a refund or a clear update.",
            "customer_name": "Jordan Lee",
            "customer_email": "jordan.lee@example.com",
            "channel": "Web Form",
            "reference_id": "ORDER-48291",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["category"] == "Refund Request"
    assert payload["priority"] == "High"
    assert payload["sentiment"] == "Frustrated"
    assert payload["escalation_needed"] is True
    assert "order is delayed" in payload["final_response"]
    assert "12 seats" not in payload["final_response"]
