"""Unit tests for optional structured LLM triage stage and rules fallback."""

import json
import httpx
import pytest

from app.config import Settings
from app.services.llm_triage import (
    DEFAULT_GEMINI_MODEL,
    LLMTriageService,
    normalize_gemini_model,
    reset_process_call_count,
)


@pytest.fixture(autouse=True)
def reset_counter():
    reset_process_call_count()
    yield
    reset_process_call_count()


def test_normalize_gemini_model_strips_prefix_and_avoids_retired_model() -> None:
    assert normalize_gemini_model("gemini/gemini-3.8-flash") == "gemini-3.8-flash"
    assert normalize_gemini_model("gemini-2.0-flash") == DEFAULT_GEMINI_MODEL
    assert normalize_gemini_model("") == DEFAULT_GEMINI_MODEL


def test_llm_triage_parses_structured_output() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "gemini-3.8-flash:generateContent" in str(request.url)
        assert "test-key" not in str(request.url)
        assert request.headers["x-goog-api-key"] == "test-key"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "category": "Delivery Issue",
                                            "priority": "High",
                                            "sentiment": "Frustrated",
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {"promptTokenCount": 95, "candidatesTokenCount": 22, "thoughtsTokenCount": 10},
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings(_env_file=None, gemini_api_key="test-key", gemini_model="gemini/gemini-3.8-flash")
    service = LLMTriageService(settings, max_calls=5, http_client=client)
    result = service.triage("Late parcel", "My package has not moved in six days.")
    assert result.source == "llm"
    assert result.category == "Delivery Issue"
    assert result.priority == "High"
    assert result.sentiment == "Frustrated"
    assert result.input_tokens == 95
    assert result.output_tokens == 32


def test_llm_triage_falls_back_to_rules_on_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings(_env_file=None, gemini_api_key="test-key")
    service = LLMTriageService(settings, max_calls=5, http_client=client)
    result = service.triage("Reset email", "I cannot log in and password reset fails.")
    assert result.source == "rules_fallback"
    assert result.category == "Account Access"
    assert result.fallback_reason == "error:ReadTimeout"


def test_llm_triage_enforces_per_process_cap() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "category": "General Question",
                                            "priority": "Low",
                                            "sentiment": "Neutral",
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    settings = Settings(_env_file=None, gemini_api_key="test-key")
    service = LLMTriageService(settings, max_calls=1, http_client=client)
    first = service.triage("Hours", "What are your opening hours?")
    second = service.triage("Hours", "What are your opening hours?")
    assert first.source == "llm"
    assert second.source == "rules_fallback"
    assert second.fallback_reason == "call_cap_reached"
    assert calls == 1
