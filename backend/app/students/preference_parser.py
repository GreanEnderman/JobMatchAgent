from __future__ import annotations

from dataclasses import dataclass

from app.core.config import get_settings
from app.core.logging import format_stage_log, get_logger, summarize_values
from app.llm.client import LLMParseError, LLMParseInvalidOutputError, extract_preference
from app.llm.schemas import ParsedPreferenceLLMResult
from app.students.preference_normalizer import (
    CITY_ALIASES,
    DIRECTION_ALIASES,
    EXCLUSION_ALIASES,
    INDUSTRY_ALIASES,
    JOB_TYPE_ALIASES,
    ParsedPreferenceNormalized,
    normalize_parsed_preference,
)

logger = get_logger("students.preference_parser")


@dataclass(frozen=True)
class PreferenceParseResult:
    parsed: ParsedPreferenceNormalized
    parser_mode: str
    parser_status: str
    fallback_used: bool


def _result_summary(result: PreferenceParseResult) -> str:
    parsed = result.parsed
    parts = [
        f"cities={len(parsed.target_cities)}",
        f"job_types={len(parsed.target_job_types)}",
        f"directions={len(parsed.target_directions)}",
        f"industries={len(parsed.target_industries)}",
        f"exclusions={len(parsed.exclusions)}",
    ]
    if result.parser_status == "fallback":
        return (
            "Preference parsed by rules after LLM fallback: "
            + ", ".join(parts)
        )
    if result.parser_mode == "rules":
        return "Preference parsed by rules: " + ", ".join(parts)
    return "Preference parsed by LLM/hybrid flow: " + ", ".join(parts)


def _extract_by_alias(text: str, aliases: dict[str, str]) -> list[str]:
    lowered = text.lower()
    result: list[str] = []
    for raw in aliases:
        if raw in lowered and raw not in result:
            result.append(raw)
    return result


def _extract_salary(text: str) -> str | None:
    compact = text.strip()
    for token in ("k-", "K-", "k/\u6708", "K/\u6708", "\u6708\u85aa", "\u85aa\u8d44", "\u85aa\u916c", "salary"):
        if token in compact:
            return compact
    return None


def _extract_accept_remote(text: str) -> bool | None:
    lowered = text.lower()
    if any(token in text for token in ("\u4e0d\u63a5\u53d7\u8fdc\u7a0b", "\u4e0d\u8003\u8651\u8fdc\u7a0b")):
        return False
    if "accept remote" in lowered or "remote" in lowered or "\u8fdc\u7a0b" in text:
        return True
    return None


def _parse_with_rules(preference_text: str) -> ParsedPreferenceNormalized:
    parsed = ParsedPreferenceLLMResult(
        target_cities=_extract_by_alias(preference_text, CITY_ALIASES),
        target_job_types=_extract_by_alias(preference_text, JOB_TYPE_ALIASES),
        target_directions=_extract_by_alias(preference_text, DIRECTION_ALIASES),
        target_industries=_extract_by_alias(preference_text, INDUSTRY_ALIASES),
        salary_expectation=_extract_salary(preference_text),
        accept_remote=_extract_accept_remote(preference_text),
        exclusions=_extract_by_alias(preference_text, EXCLUSION_ALIASES),
        confidence=None,
        raw_summary=preference_text.strip()[:200] or None,
    )
    return normalize_parsed_preference(parsed)


def _merge_unique_values(*value_groups: list[str] | None) -> list[str]:
    merged: list[str] = []
    for values in value_groups:
        for value in values or []:
            if value not in merged:
                merged.append(value)
    return merged


def _merge_preference(
    *,
    explicit_target_cities: list[str] | None,
    explicit_target_job_types: list[str] | None,
    explicit_target_directions: list[str] | None,
    explicit_target_industries: list[str] | None,
    llm_parsed: ParsedPreferenceNormalized,
    rules_parsed: ParsedPreferenceNormalized,
) -> ParsedPreferenceNormalized:
    return ParsedPreferenceNormalized(
        target_cities=explicit_target_cities
        or _merge_unique_values(llm_parsed.target_cities, rules_parsed.target_cities),
        target_job_types=explicit_target_job_types
        or _merge_unique_values(llm_parsed.target_job_types, rules_parsed.target_job_types),
        target_directions=explicit_target_directions
        or _merge_unique_values(llm_parsed.target_directions, rules_parsed.target_directions),
        target_industries=explicit_target_industries
        or _merge_unique_values(llm_parsed.target_industries, rules_parsed.target_industries),
        salary_expectation=llm_parsed.salary_expectation or rules_parsed.salary_expectation,
        accept_remote=llm_parsed.accept_remote
        if llm_parsed.accept_remote is not None
        else rules_parsed.accept_remote,
        exclusions=_merge_unique_values(llm_parsed.exclusions, rules_parsed.exclusions),
        confidence=llm_parsed.confidence,
    )


def parse_preference_text(
    *,
    preference_text: str,
    explicit_target_cities: list[str] | None = None,
    explicit_target_job_types: list[str] | None = None,
    explicit_target_directions: list[str] | None = None,
    explicit_target_industries: list[str] | None = None,
) -> PreferenceParseResult:
    settings = get_settings()
    mode = settings.preference_parser_mode
    rules_parsed = _parse_with_rules(preference_text)

    logger.info(
        format_stage_log(
            "preference.parse_started",
            stage="preference_parse",
            status="started",
            summary="Preference parsing started",
            next_action="run_rules_or_llm_parser",
            parser_mode=mode,
        )
    )

    if mode == "rules":
        result = PreferenceParseResult(
            parsed=_merge_preference(
                explicit_target_cities=explicit_target_cities,
                explicit_target_job_types=explicit_target_job_types,
                explicit_target_directions=explicit_target_directions,
                explicit_target_industries=explicit_target_industries,
                llm_parsed=ParsedPreferenceNormalized(),
                rules_parsed=rules_parsed,
            ),
            parser_mode=mode,
            parser_status="ok",
            fallback_used=False,
        )
    else:
        try:
            llm_raw = extract_preference(preference_text)
            if llm_raw.confidence is not None and llm_raw.confidence < 0.30:
                raise LLMParseInvalidOutputError("llm_confidence_below_threshold")
            llm_parsed = normalize_parsed_preference(llm_raw)
            fallback_used = False
            parser_status = "ok"
        except LLMParseError as exc:
            logger.warning(
                format_stage_log(
                    "preference.parse_fallback",
                    stage="preference_parse",
                    status="warning",
                    summary="LLM parse failed, fell back to rules parser",
                    next_action="continue_with_rules_result",
                    parser_mode=mode,
                    parser_status="fallback",
                    fallback_used=True,
                    error=str(exc),
                )
            )
            llm_parsed = ParsedPreferenceNormalized()
            fallback_used = True
            parser_status = "fallback"

        result = PreferenceParseResult(
            parsed=_merge_preference(
                explicit_target_cities=explicit_target_cities,
                explicit_target_job_types=explicit_target_job_types,
                explicit_target_directions=explicit_target_directions,
                explicit_target_industries=explicit_target_industries,
                llm_parsed=llm_parsed,
                rules_parsed=rules_parsed,
            ),
            parser_mode=mode,
            parser_status=parser_status,
            fallback_used=fallback_used,
        )

    logger.info(
        format_stage_log(
            "preference.parse_completed",
            stage="preference_parse",
            status=result.parser_status,
            summary=_result_summary(result),
            next_action="persist_preference",
            parser_mode=result.parser_mode,
            parser_status=result.parser_status,
            fallback_used=result.fallback_used,
            parsed_cities=summarize_values(result.parsed.target_cities),
            parsed_job_types=summarize_values(result.parsed.target_job_types),
            parsed_directions=summarize_values(result.parsed.target_directions),
            parsed_industries=summarize_values(result.parsed.target_industries),
            parsed_exclusions=summarize_values(result.parsed.exclusions),
            llm_confidence=result.parsed.confidence,
        )
    )
    return result
