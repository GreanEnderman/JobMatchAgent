from __future__ import annotations

import json
from urllib import error

import pytest

from app.core.config import get_settings
from app.llm.client import (
    LLMParseInvalidOutputError,
    LLMParseTransportError,
    extract_preference,
)


class _FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload, ensure_ascii=False).encode("utf-8")

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


def test_extract_preference_parses_structured_output(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example-proxy.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-5.4-mini")
    get_settings.cache_clear()

    def fake_urlopen(req, timeout):  # type: ignore[no-untyped-def]
        assert req.full_url == "https://example-proxy.test/v1/responses"
        assert timeout == get_settings().preference_parser_timeout_seconds
        return _FakeResponse(
            {
                "output": [
                    {
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(
                                    {
                                        "target_cities": ["上海"],
                                        "target_job_types": ["internship"],
                                        "target_directions": ["frontend"],
                                        "target_industries": ["internet"],
                                        "salary_expectation": "6k-10k",
                                        "accept_remote": True,
                                        "exclusions": ["sales"],
                                        "confidence": 0.93,
                                        "raw_summary": "希望找上海前端实习，优先互联网公司。",
                                    },
                                    ensure_ascii=False,
                                ),
                            }
                        ]
                    }
                ]
            }
        )

    monkeypatch.setattr("app.llm.client.request.urlopen", fake_urlopen)

    result = extract_preference("希望找上海前端实习，优先互联网公司。")

    assert result.target_cities == ["上海"]
    assert result.target_job_types == ["internship"]
    assert result.target_directions == ["frontend"]
    assert result.confidence == pytest.approx(0.93)
    get_settings.cache_clear()


def test_extract_preference_raises_for_invalid_schema(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example-proxy.test/v1")
    get_settings.cache_clear()

    def fake_urlopen(req, timeout):  # type: ignore[no-untyped-def]
        return _FakeResponse({"output": [{"content": [{"type": "output_text", "text": "{\"foo\":1}"}]}]})

    monkeypatch.setattr("app.llm.client.request.urlopen", fake_urlopen)

    with pytest.raises(LLMParseInvalidOutputError):
        extract_preference("希望找上海前端实习")
    get_settings.cache_clear()


def test_extract_preference_raises_for_auth_error(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "bad-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example-proxy.test/v1")
    get_settings.cache_clear()

    def fake_urlopen(req, timeout):  # type: ignore[no-untyped-def]
        raise error.HTTPError(req.full_url, 401, "Unauthorized", hdrs=None, fp=None)

    monkeypatch.setattr("app.llm.client.request.urlopen", fake_urlopen)

    with pytest.raises(LLMParseTransportError):
        extract_preference("希望找上海前端实习")
    get_settings.cache_clear()
