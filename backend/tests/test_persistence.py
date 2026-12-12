"""SQLite persistence tests verifying durability across store restarts."""

from datetime import datetime, timezone

import pytest

from app.config import Settings
from app.data import KNOWLEDGE_ARTICLES, build_seed_tickets
from app.models import (
    KnowledgeArticle,
    KnowledgeArticleCreate,
    TicketCreate,
    TicketNote,
)
from app.services.store import StaleTicketError, TicketStore
from app.services.workflow import WorkflowService


def test_sqlite_persists_tickets_notes_and_knowledge_across_restarts(tmp_path) -> None:
    db_file = str(tmp_path / "resolveai_test.db")
    workflow = WorkflowService(Settings(_env_file=None))
    seed_tickets = workflow.build_demo_tickets(build_seed_tickets())
    seed_articles = [KnowledgeArticle(**item) for item in KNOWLEDGE_ARTICLES]

    store1 = TicketStore(seed_tickets, max_tickets=100, db_path=db_file, articles=seed_articles)
    assert store1.storage_kind == "sqlite"

    new_id = store1.next_id()
    created = workflow.create_ticket(
        new_id,
        TicketCreate(
            subject="Webhook delivery returning 502",
            message="Our billing webhook endpoint started getting 502 responses after yesterday's deploy.",
            customer_name="Tariq Mensah",
            customer_email="tariq@example.com",
            channel="Web Form",
        ),
    )
    analyzed = workflow.analyze(created, articles=store1.list_articles())
    noted = analyzed.model_copy(
        update={
            "assignee": "David Park",
            "notes": [
                TicketNote(
                    id="note_1",
                    author="David Park",
                    body="Reproduced 502 on TLS handshake.",
                    created_at=datetime.now(timezone.utc),
                )
            ],
        }
    )
    store1.save(noted)

    kb_created = store1.create_article(
        KnowledgeArticleCreate(
            title="Webhook retry backoff policy",
            category="Technical Bug",
            summary="Exponential backoff schedule for failed webhook deliveries.",
            content="Webhooks retry up to 8 times over 24 hours with exponential backoff.",
        )
    )
    store1.close()

    # Re-open a fresh TicketStore pointing to the exact same SQLite database
    store2 = TicketStore([], max_tickets=100, db_path=db_file, articles=[])
    reloaded = store2.get(new_id)
    assert reloaded is not None
    assert reloaded.subject == "Webhook delivery returning 502"
    assert reloaded.assignee == "David Park"
    assert len(reloaded.notes) == 1
    assert reloaded.notes[0].body == "Reproduced 502 on TLS handshake."

    reloaded_article = store2.get_article(kb_created.id)
    assert reloaded_article is not None
    assert reloaded_article.title == "Webhook retry backoff policy"
    assert store2.next_id() == f"TICK-{int(new_id.split('-')[1]) + 1}"
    store2.close()


def test_deleted_seed_articles_stay_deleted_after_restart(tmp_path) -> None:
    db_file = str(tmp_path / "policies.db")
    store = TicketStore([], db_path=db_file)
    assert store.list_articles()
    for article in store.list_articles():
        assert store.delete_article(article.id)
    store.close()

    reopened = TicketStore([], db_path=db_file)
    assert reopened.list_articles() == []
    reopened.close()


def test_concurrent_update_cannot_overwrite_newer_ticket(tmp_path) -> None:
    db_file = str(tmp_path / "concurrent.db")
    workflow = WorkflowService(Settings(_env_file=None))
    store = TicketStore(workflow.build_demo_tickets(build_seed_tickets()), db_path=db_file)
    other = TicketStore([], db_path=db_file)
    previous = store.list()[0]
    first = previous.model_copy(update={"assignee": "Maya Lin", "updated_at": datetime.now(timezone.utc)})
    second = previous.model_copy(update={"assignee": "David Park", "updated_at": datetime.now(timezone.utc)})

    store.replace(previous, first)
    with pytest.raises(StaleTicketError):
        other.replace(previous, second)
    assert other.get(previous.id).assignee == "Maya Lin"
    other.close()
    store.close()
