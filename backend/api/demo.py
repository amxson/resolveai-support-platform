"""Serve the public demo with an isolated, short-lived SQLite database per call."""

from http.server import BaseHTTPRequestHandler
import json
import os
import re
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError

# The hosted demo has its own runtime. Live triage uses only TRIAGE_OPENAI_API_KEY, with
# call limits, and falls back to keyword rules. The CrewAI path stays off.
os.environ["DATABASE_PATH"] = ":memory:"
os.environ["DEMO_MODE"] = "true"
os.environ["API_TOKEN"] = ""
os.environ["GEMINI_API_KEY"] = ""

from app import main
from app.models import (
    KnowledgeArticle, KnowledgeArticleCreate, KnowledgeArticleUpdate, Ticket,
    TicketApproveRequest, TicketCreate, TicketNoteCreate, TicketUpdate,
)
from app.services.ai_triage import client_id
from app.services.store import TicketStore


MAX_BODY = 2_000_000
MAX_TICKETS = 30
MAX_ARTICLES = 20

MUTATIONS = [
    ("POST", r"/tickets", main.create_ticket, TicketCreate),
    ("PATCH", r"/tickets/(TICK-\d+)", main.update_ticket, TicketUpdate),
    ("POST", r"/tickets/(TICK-\d+)/approve", main.approve_ticket, TicketApproveRequest),
    ("POST", r"/tickets/(TICK-\d+)/notes", main.add_ticket_note, TicketNoteCreate),
    ("POST", r"/tickets/(TICK-\d+)/analyze", main.analyze_ticket, None),
    ("POST", r"/knowledge-base", main.create_knowledge_article, KnowledgeArticleCreate),
    ("PATCH", r"/knowledge-base/(KB-\d+)", main.update_knowledge_article, KnowledgeArticleUpdate),
    ("DELETE", r"/knowledge-base/(KB-\d+)", main.delete_knowledge_article, None),
]


class DemoState(BaseModel):
    tickets: list[Ticket] = Field(max_length=MAX_TICKETS)
    knowledge: list[KnowledgeArticle] = Field(max_length=MAX_ARTICLES)


class DemoRequest(BaseModel):
    state: DemoState | None = None
    method: str = "GET"
    path: str = "/snapshot"
    payload: dict[str, Any] | None = None


def apply_mutation(request: DemoRequest) -> BaseModel | None:
    for method, pattern, action, payload_type in MUTATIONS:
        if request.method != method or not (match := re.fullmatch(pattern, request.path)):
            continue
        main.guard_write(authorization=None)
        args = match.groups()
        if payload_type is not None:
            args += (payload_type.model_validate(request.payload or {}),)
        result = action(*args)
        return result if isinstance(result, BaseModel) else None
    raise HTTPException(status_code=400, detail="Unsupported demo operation.")


def run_demo(request: DemoRequest) -> tuple[int, dict[str, Any]]:
    if request.state is None:
        tickets = main.store.list()
        knowledge = main.store.list_articles()
    else:
        tickets = request.state.tickets
        knowledge = request.state.knowledge

    if request.method == "POST" and request.path == "/knowledge-base" and len(knowledge) >= MAX_ARTICLES:
        return 409, {"detail": "Delete a demo policy before adding another."}

    if len({ticket.id for ticket in tickets}) != len(tickets) or len({article.id for article in knowledge}) != len(knowledge):
        return 400, {"detail": "Duplicate records in the demo session."}

    store = TicketStore(tickets, max_tickets=MAX_TICKETS, articles=knowledge)
    token = main.request_store.set(store)
    try:
        if request.method == "GET" and request.path == "/snapshot":
            result = {
                "tickets": [ticket.model_dump(mode="json") for ticket in main._enrich_customer_counts(store.list())],
                "analytics": main.analytics().model_dump(mode="json"),
                "knowledge": [article.model_dump(mode="json") for article in store.list_articles()],
                "health": main.health().model_dump(mode="json", exclude={"storage", "message"})
                | {"storage": "Browser session", "message": f"{main.health().message} Demo changes are stored in this browser."},
            }
            return 200, {"result": result}

        record = apply_mutation(request)
        result = record.model_dump(mode="json") if record is not None else None

        state = DemoState(tickets=store.list(), knowledge=store.list_articles())
        return 200, {"result": result, "state": state.model_dump(mode="json")}
    except HTTPException as error:
        return error.status_code, {"detail": error.detail}
    except ValidationError as error:
        return 422, {"detail": error.errors(include_context=False, include_input=False)}
    except main.StoreFullError:
        return 409, {"detail": "This browser demo reached its ticket limit."}
    finally:
        main.request_store.reset(token)
        store.close()


class handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.reply(200, {"status": "ready", "mode": "browser-demo"})

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                self.reply(413, {"detail": "Demo session is too large."})
                return
            request = DemoRequest.model_validate_json(self.rfile.read(length))
        except ValueError:
            self.reply(400, {"detail": "Invalid demo request."})
            return

        # Vercel sets x-real-ip itself, so a visitor cannot choose it.
        token = client_id.set(self.headers.get("x-real-ip", "unknown"))
        try:
            status, result = run_demo(request)
        except (ValueError, OverflowError):
            self.reply(400, {"detail": "Invalid demo session."})
            return
        finally:
            client_id.reset(token)
        self.reply(status, result)

    def reply(self, status: int, result: dict[str, Any]) -> None:
        body = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
