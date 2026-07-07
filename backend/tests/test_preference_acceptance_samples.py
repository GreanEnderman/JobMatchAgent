from __future__ import annotations

from app.core.config import get_settings
from app.students.preference_parser import parse_preference_text


def test_preference_sample_a(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "rules")
    get_settings.cache_clear()

    result = parse_preference_text(
        preference_text=(
            "\u6211\u5e0c\u671b\u5bfb\u627e\u4e0a\u6d77\u6216\u676d\u5dde\u7684\u524d\u7aef\u5f00\u53d1\u5b9e\u4e60\u3001"
            "\u4ea7\u54c1\u8fd0\u8425\u5b9e\u4e60\u5c97\u4f4d\uff0c\u4f18\u5148\u8003\u8651\u4e92\u8054\u7f51\u6216 AI "
            "\u76f8\u5173\u516c\u53f8\uff0c\u671f\u671b\u6708\u85aa 6k-10k\u3002"
            "\u4e0d\u8003\u8651\u7eaf\u9500\u552e\u5c97\u4f4d\uff0c\u4e5f\u4e0d\u8003\u8651\u957f\u671f\u51fa\u5dee\u5c97\u4f4d\u3002"
        )
    )

    assert result.parsed.target_cities == ["\u4e0a\u6d77", "\u676d\u5dde"]
    assert result.parsed.target_job_types == ["internship"]
    assert result.parsed.target_directions == ["frontend", "product_ops"]
    assert result.parsed.target_industries == ["internet", "ai"]
    assert result.parsed.salary_expectation is not None
    assert result.parsed.exclusions == ["sales", "long_travel"]
    get_settings.cache_clear()


def test_preference_sample_b(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "rules")
    get_settings.cache_clear()

    result = parse_preference_text(
        preference_text=(
            "\u60f3\u627e\u5317\u4eac\u7684\u540e\u7aef\u5168\u804c\u5c97\u4f4d\uff0c"
            "\u63a5\u53d7 remote\uff0c\u4f18\u5148\u4f01\u4e1a\u670d\u52a1\u6216\u8005\u91d1\u878d\u79d1\u6280\u3002"
        )
    )

    assert result.parsed.target_cities == ["\u5317\u4eac"]
    assert result.parsed.target_job_types == ["fulltime"]
    assert result.parsed.target_directions == ["backend"]
    assert result.parsed.target_industries == ["fintech", "enterprise_software"]
    assert result.parsed.accept_remote is True
    get_settings.cache_clear()


def test_preference_sample_c(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "rules")
    get_settings.cache_clear()

    result = parse_preference_text(
        preference_text=(
            "\u6211\u60f3\u505a\u6570\u636e\u5206\u6790\u6216\u8005\u5546\u4e1a\u5206\u6790\uff0c"
            "\u57ce\u5e02\u4e0d\u9650\uff0c\u4e0d\u8003\u8651\u5916\u5305\u3002"
        )
    )

    assert result.parsed.target_cities == []
    assert result.parsed.target_job_types == []
    assert result.parsed.target_directions == ["data_analyst", "business_analyst"]
    assert result.parsed.exclusions == ["outsourcing"]
    get_settings.cache_clear()


def test_preference_sample_d(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "rules")
    get_settings.cache_clear()

    result = parse_preference_text(
        preference_text="\u5e0c\u671b\u6709\u8f6c\u6b63\u673a\u4f1a\u7684\u6691\u671f\u5b9e\u4e60\uff0c\u5730\u70b9\u6df1\u5733\u3002"
    )

    assert result.parsed.target_cities == ["\u6df1\u5733"]
    assert result.parsed.target_job_types == ["internship"]
    get_settings.cache_clear()


def test_preference_sample_e(monkeypatch) -> None:
    monkeypatch.setenv("PREFERENCE_PARSER_MODE", "rules")
    get_settings.cache_clear()

    result = parse_preference_text(
        preference_text="\u5148\u770b\u770b\u6709\u4ec0\u4e48\u5408\u9002\u7684\u673a\u4f1a\u3002"
    )

    assert result.parsed.target_cities == []
    assert result.parsed.target_job_types == []
    assert result.parsed.target_directions == []
    assert result.parsed.target_industries == []
    assert result.parsed.exclusions == []
    get_settings.cache_clear()
