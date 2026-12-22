"""Optional single-call structured LLM triage stage with cap, timeout, and rules fallback."""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import Settings
from app.services.workflow import WorkflowService

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"

ALLOWED_CATEGORIES = (
    "Technical Bug",
    "Payment Issue",
    "Refund Request",
    "Account Access",
    "Damaged Product",
    "Delivery Issue",
    "Pricing Question",
    "General Question",
)
ALLOWED_PRIORITIES = ("Low", "Medium", "High", "Urgent")
ALLOWED_SENTIMENTS = ("Positive", "Neutral", "Frustrated", "Negative")

_PROCESS_CALL_LOCK = threading.Lock()
_PROCESS_CALL_COUNT = 0


def reset_process_call_count() -> None:
    """Reset the per-process LLM call counter (for tests and isolated eval runs)."""
    global _PROCESS_CALL_COUNT
    with _PROCESS_CALL_LOCK:
        _PROCESS_CALL_COUNT = 0


def get_process_call_count() -> int:
    with _PROCESS_CALL_LOCK:
        return _PROCESS_CALL_COUNT


def normalize_gemini_model(model_name: str | None) -> str:
    raw = (model_name or "").strip()
    if raw.startswith("gemini/"):
        raw = raw.split("/", 1)[1].strip()
    if not raw or raw == "gemini-2.0-flash":
        return DEFAULT_GEMINI_MODEL
    return raw


@dataclass(frozen=True)
class TriageResult:
    category: str
    priority: str
    sentiment: str
    source: str
    latency_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    model: str | None = None
    fallback_reason: str | None = None


class LLMTriageService:
    """Classify category, priority, and sentiment with one structured Gemini call."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        max_calls: int | None = None,
        timeout_seconds: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or Settings(_env_file=None)
        env_cap = int(os.getenv("LLM_TRIAGE_MAX_CALLS", "200"))
        self.max_calls = max_calls if max_calls is not None else env_cap
        self.timeout_seconds = timeout_seconds
        self._http_client = http_client

    def _rules_fallback(self, subject: str, message: str, reason: str, start: float) -> TriageResult:
        text = message.lower()
        category = WorkflowService._classify(text)
        sentiment = WorkflowService._sentiment(text)
        priority = WorkflowService._priority(text, category, sentiment)
        return TriageResult(
            category=category,
            priority=priority,
            sentiment=sentiment,
            source="rules_fallback",
            latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
            fallback_reason=reason,
        )

    def _reserve_call_slot(self) -> bool:
        global _PROCESS_CALL_COUNT
        with _PROCESS_CALL_LOCK:
            if _PROCESS_CALL_COUNT >= self.max_calls:
                return False
            _PROCESS_CALL_COUNT += 1
            return True

    def triage(self, subject: str, message: str) -> TriageResult:
        start = time.perf_counter()
        api_key = (self.settings.gemini_api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        if not api_key:
            return self._rules_fallback(subject, message, "missing_api_key", start)

        if not self._reserve_call_slot():
            return self._rules_fallback(subject, message, "call_cap_reached", start)

        model = normalize_gemini_model(
            self.settings.gemini_model or os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        prompt = (
            "Classify this customer support ticket into exact allowed labels.\n"
            f"Allowed categories: {', '.join(ALLOWED_CATEGORIES)}\n"
            f"Allowed priorities: {', '.join(ALLOWED_PRIORITIES)}\n"
            f"Allowed sentiments: {', '.join(ALLOWED_SENTIMENTS)}\n\n"
            f"Subject: {subject}\n"
            f"Message: {message}"
        )
        # Send the key as a header so it never appears in logged URLs.
        headers = {"x-goog-api-key": api_key}
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                # Thinking tokens count toward this limit, so leave room for them.
                "maxOutputTokens": 2048,
                "thinkingConfig": {"thinkingLevel": "low"},
                "responseMimeType": "application/json",
                "responseSchema": {
                    "type": "OBJECT",
                    "properties": {
                        "category": {"type": "STRING", "enum": list(ALLOWED_CATEGORIES)},
                        "priority": {"type": "STRING", "enum": list(ALLOWED_PRIORITIES)},
                        "sentiment": {"type": "STRING", "enum": list(ALLOWED_SENTIMENTS)},
                    },
                    "required": ["category", "priority", "sentiment"],
                },
            },
        }

        try:
            if self._http_client is not None:
                response = self._http_client.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            body = response.json()
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            category = parsed["category"]
            priority = parsed["priority"]
            sentiment = parsed["sentiment"]
            if (
                category not in ALLOWED_CATEGORIES
                or priority not in ALLOWED_PRIORITIES
                or sentiment not in ALLOWED_SENTIMENTS
            ):
                return self._rules_fallback(subject, message, "invalid_enum_output", start)
            usage = body.get("usageMetadata") or {}
            return TriageResult(
                category=category,
                priority=priority,
                sentiment=sentiment,
                source="llm",
                latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
                input_tokens=int(usage.get("promptTokenCount", 0) or 0),
                output_tokens=int(usage.get("candidatesTokenCount", 0) or 0)
                + int(usage.get("thoughtsTokenCount", 0) or 0),
                model=model,
            )
        except Exception as exc:
            return self._rules_fallback(subject, message, f"error:{type(exc).__name__}", start)
