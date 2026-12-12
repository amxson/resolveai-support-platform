"""Thread-safe SQLite-backed store for tickets and knowledge base articles."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
import sqlite3

from app.data import KNOWLEDGE_ARTICLES
from app.models import (
    KnowledgeArticle,
    KnowledgeArticleCreate,
    KnowledgeArticleUpdate,
    Ticket,
)


class StoreFullError(ValueError):
    pass


class StaleTicketError(ValueError):
    pass


class TicketStore:
    """Persistent SQLite WAL store (with :memory: support for isolated unit tests)."""

    def __init__(
        self,
        tickets: list[Ticket],
        max_tickets: int = 500,
        db_path: str | None = None,
        articles: list[KnowledgeArticle] | None = None,
    ) -> None:
        self._lock = RLock()
        self._max_tickets = max_tickets
        self._storage_kind = "sqlite" if db_path and db_path != ":memory:" else "memory"

        if self._storage_kind == "sqlite" and db_path:
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(db_path, check_same_thread=False)
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
        else:
            self._conn = sqlite3.connect(":memory:", check_same_thread=False)

        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self._seed_if_empty(tickets, articles)
        self._counter = self._compute_initial_ticket_counter()
        self._kb_counter = self._compute_initial_kb_counter()

    @property
    def storage_kind(self) -> str:
        return self._storage_kind

    @property
    def max_tickets(self) -> int:
        return self._max_tickets

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    customer_email TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS knowledge_articles (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    content TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    usage_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self._conn.execute("CREATE TABLE IF NOT EXISTS store_flags (name TEXT PRIMARY KEY)")

    def _seed_if_empty(
        self,
        tickets: list[Ticket],
        articles: list[KnowledgeArticle] | None,
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            ticket_count = self._conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
            if ticket_count == 0 and tickets:
                for ticket in tickets:
                    self._conn.execute(
                        """
                        INSERT INTO tickets (id, created_at, updated_at, customer_email, payload_json)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            ticket.id,
                            ticket.created_at.isoformat(),
                            ticket.updated_at.isoformat(),
                            str(ticket.customer.email).lower(),
                            ticket.model_dump_json(),
                        ),
                    )

            article_count = self._conn.execute(
                "SELECT COUNT(*) FROM knowledge_articles"
            ).fetchone()[0]
            seed_articles = (
                articles
                if articles is not None
                else [KnowledgeArticle(**item) for item in KNOWLEDGE_ARTICLES]
            )
            newly_initialized = self._conn.execute(
                "INSERT OR IGNORE INTO store_flags (name) VALUES ('knowledge_initialized')"
            ).rowcount == 1
            if newly_initialized and article_count == 0 and seed_articles:
                for article in seed_articles:
                    self._conn.execute(
                        """
                        INSERT INTO knowledge_articles (
                            id, title, category, summary, content, updated_at, usage_count
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            article.id,
                            article.title,
                            article.category,
                            article.summary,
                            article.content,
                            article.updated_at,
                            article.usage_count,
                        ),
                    )

    def _compute_initial_ticket_counter(self) -> int:
        with self._lock:
            rows = self._conn.execute("SELECT id FROM tickets").fetchall()
            max_num = 0
            for row in rows:
                suffix = str(row["id"]).split("-")[-1]
                if suffix.isdigit():
                    max_num = max(max_num, int(suffix))
            return max_num + 1

    def _compute_initial_kb_counter(self) -> int:
        with self._lock:
            rows = self._conn.execute("SELECT id FROM knowledge_articles").fetchall()
            max_num = 0
            for row in rows:
                suffix = str(row["id"]).split("-")[-1]
                if suffix.isdigit():
                    max_num = max(max_num, int(suffix))
            return max_num + 1

    def count(self) -> int:
        with self._lock:
            return int(
                self._conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
            )

    def count_by_customer(self, email: str) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) FROM tickets WHERE customer_email = ?",
                (email.strip().lower(),),
            ).fetchone()
            return int(row[0]) if row else 0

    def list(self) -> list[Ticket]:
        with self._lock:
            rows = self._conn.execute("SELECT payload_json FROM tickets").fetchall()
            tickets = [Ticket.model_validate_json(row["payload_json"]) for row in rows]
            tickets.sort(key=lambda item: item.created_at, reverse=True)
            return [ticket.model_copy(deep=True) for ticket in tickets]

    def get(self, ticket_id: str) -> Ticket | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload_json FROM tickets WHERE id = ?",
                (ticket_id,),
            ).fetchone()
            if not row:
                return None
            return Ticket.model_validate_json(row["payload_json"]).model_copy(deep=True)

    def ensure_capacity(self) -> None:
        with self._lock:
            if self.count() >= self._max_tickets:
                raise StoreFullError("Ticket storage capacity reached.")

    def next_id(self) -> str:
        with self._lock:
            ticket_id = f"TICK-{self._counter}"
            self._counter += 1
            return ticket_id

    def save(self, ticket: Ticket) -> Ticket:
        stored = ticket.model_copy(deep=True)
        with self._lock, self._conn:
            exists = self._conn.execute(
                "SELECT 1 FROM tickets WHERE id = ?",
                (stored.id,),
            ).fetchone()
            if not exists and self.count() >= self._max_tickets:
                raise StoreFullError("Ticket storage capacity reached.")
            self._conn.execute(
                """
                INSERT INTO tickets (id, created_at, updated_at, customer_email, payload_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    customer_email = excluded.customer_email,
                    payload_json = excluded.payload_json
                """,
                (
                    stored.id,
                    stored.created_at.isoformat(),
                    stored.updated_at.isoformat(),
                    str(stored.customer.email).lower(),
                    stored.model_dump_json(),
                ),
            )
            return stored.model_copy(deep=True)

    def replace(self, previous: Ticket, updated: Ticket) -> Ticket:
        with self._lock, self._conn:
            cursor = self._conn.execute(
                """
                UPDATE tickets
                SET updated_at = ?, customer_email = ?, payload_json = ?
                WHERE id = ? AND updated_at = ?
                """,
                (
                    updated.updated_at.isoformat(),
                    str(updated.customer.email).lower(),
                    updated.model_dump_json(),
                    previous.id,
                    previous.updated_at.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise StaleTicketError(previous.id)
        return updated

    # ---- Knowledge Base CRUD ----

    @staticmethod
    def _row_to_article(row: sqlite3.Row) -> KnowledgeArticle:
        return KnowledgeArticle(
            id=row["id"],
            title=row["title"],
            category=row["category"],
            summary=row["summary"],
            content=row["content"],
            updated_at=row["updated_at"],
            usage_count=row["usage_count"],
        )

    def list_articles(self) -> list[KnowledgeArticle]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM knowledge_articles ORDER BY id ASC"
            ).fetchall()
            return [self._row_to_article(row) for row in rows]

    def get_article(self, article_id: str) -> KnowledgeArticle | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM knowledge_articles WHERE id = ?",
                (article_id,),
            ).fetchone()
            return self._row_to_article(row) if row else None

    def create_article(self, payload: KnowledgeArticleCreate) -> KnowledgeArticle:
        with self._lock, self._conn:
            article_id = f"KB-{self._kb_counter:03d}"
            self._kb_counter += 1
            updated_at = datetime.now(timezone.utc).strftime("%b %d, %Y")
            article = KnowledgeArticle(
                id=article_id,
                title=payload.title,
                category=payload.category,
                summary=payload.summary,
                content=payload.content,
                updated_at=updated_at,
                usage_count=0,
            )
            self._conn.execute(
                """
                INSERT INTO knowledge_articles (
                    id, title, category, summary, content, updated_at, usage_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    article.id,
                    article.title,
                    article.category,
                    article.summary,
                    article.content,
                    article.updated_at,
                    article.usage_count,
                ),
            )
            return article

    def update_article(
        self, article_id: str, payload: KnowledgeArticleUpdate
    ) -> KnowledgeArticle | None:
        with self._lock, self._conn:
            existing = self.get_article(article_id)
            if not existing:
                return None
            updated = existing.model_copy(
                update={
                    "title": payload.title if payload.title is not None else existing.title,
                    "category": payload.category
                    if payload.category is not None
                    else existing.category,
                    "summary": payload.summary
                    if payload.summary is not None
                    else existing.summary,
                    "content": payload.content
                    if payload.content is not None
                    else existing.content,
                    "updated_at": datetime.now(timezone.utc).strftime("%b %d, %Y"),
                }
            )
            self._conn.execute(
                """
                UPDATE knowledge_articles
                SET title = ?, category = ?, summary = ?, content = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    updated.title,
                    updated.category,
                    updated.summary,
                    updated.content,
                    updated.updated_at,
                    article_id,
                ),
            )
            return updated

    def delete_article(self, article_id: str) -> bool:
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM knowledge_articles WHERE id = ?",
                (article_id,),
            )
            return cursor.rowcount > 0

    def increment_article_usage(self, article_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE knowledge_articles SET usage_count = usage_count + 1 WHERE id = ?",
                (article_id,),
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()
