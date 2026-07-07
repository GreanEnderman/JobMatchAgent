from __future__ import annotations

from app.core.config import get_settings
from app.llm.client import LLMParseTransportError
from app.students.preference_parser import parse_preference_text


def test_parse_preference_text_rules_mode_extracts_structured_fields(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "rules")
    get_settings.cache_clear()

    result = parse_preference_text(
        preference_text=(
            "我希望寻找上海或杭州的前端开发实习、"
            "产品运营实习岗位，优先考虑互联网或 AI "
            "相关公司，期望月薪 6k-10k。"
            "不考虑纯销售岗位，也不考虑长期出差岗位。"
        )
    )

    assert result.parser_mode == "rules"
    assert result.parser_status == "ok"
    assert result.fallback_used is False
    assert result.parsed.target_cities == ["上海", "杭州"]
    assert result.parsed.target_job_types == ["internship"]
    assert result.parsed.target_directions == ["frontend", "product_ops"]
    assert result.parsed.target_industries == ["internet", "ai"]
    assert result.parsed.salary_expectation is not None
    assert result.parsed.exclusions == ["sales", "long_travel"]
    get_settings.cache_clear()


def test_parse_preference_text_hybrid_mode_falls_back_to_rules(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "hybrid")
    get_settings.cache_clear()

    def fake_extract_preference(_: str):
        raise LLMParseTransportError("missing_openai_api_key")

    monkeypatch.setattr("app.students.preference_parser.extract_preference", fake_extract_preference)

    result = parse_preference_text(
        preference_text=(
            "希望找上海的前端实习，"
            "优先互联网公司，不考虑销售。"
        ),
    )

    assert result.parser_mode == "hybrid"
    assert result.parser_status == "fallback"
    assert result.fallback_used is True
    assert result.parsed.target_cities == ["上海"]
    assert result.parsed.target_job_types == ["internship"]
    assert result.parsed.target_directions == ["frontend"]
    assert result.parsed.target_industries == ["internet"]
    assert result.parsed.exclusions == ["sales"]
    get_settings.cache_clear()


def test_parse_preference_text_hybrid_mode_falls_back_for_low_confidence(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "hybrid")
    get_settings.cache_clear()

    def fake_extract_preference(_: str):
        from app.llm.schemas import ParsedPreferenceLLMResult

        return ParsedPreferenceLLMResult(
            target_cities=["浦东"],
            target_job_types=["internship"],
            target_directions=["frontend"],
            target_industries=["internet"],
            exclusions=[],
            confidence=0.2,
            raw_summary="low confidence result",
        )

    monkeypatch.setattr("app.students.preference_parser.extract_preference", fake_extract_preference)

    result = parse_preference_text(
        preference_text="希望找上海的前端实习，优先互联网公司。",
    )

    assert result.parser_mode == "hybrid"
    assert result.parser_status == "fallback"
    assert result.fallback_used is True
    assert result.parsed.target_cities == ["上海"]
    assert result.parsed.target_job_types == ["internship"]
    assert result.parsed.target_directions == ["frontend"]
    assert result.parsed.target_industries == ["internet"]
    get_settings.cache_clear()


def test_parse_preference_text_hybrid_mode_merges_partial_llm_and_rules(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "hybrid")
    get_settings.cache_clear()

    def fake_extract_preference(_: str):
        from app.llm.schemas import ParsedPreferenceLLMResult

        return ParsedPreferenceLLMResult(
            target_cities=["上海"],
            target_job_types=["internship"],
            target_directions=["frontend"],
            target_industries=["ai"],
            exclusions=[],
            confidence=0.92,
            raw_summary="partial llm result",
        )

    monkeypatch.setattr("app.students.preference_parser.extract_preference", fake_extract_preference)

    result = parse_preference_text(
        preference_text=(
            "我希望寻找上海或杭州的前端开发实习、"
            "产品运营实习岗位，优先考虑互联网或 AI 相关公司，"
            "不考虑纯销售岗位，也不考虑长期出差岗位。"
        ),
    )

    assert result.parser_mode == "hybrid"
    assert result.parser_status == "ok"
    assert result.fallback_used is False
    assert result.parsed.target_cities == ["上海", "杭州"]
    assert result.parsed.target_job_types == ["internship"]
    assert result.parsed.target_directions == ["frontend", "product_ops"]
    assert result.parsed.target_industries == ["ai", "internet"]
    assert result.parsed.exclusions == ["sales", "long_travel"]
    get_settings.cache_clear()
