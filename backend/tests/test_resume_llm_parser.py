from __future__ import annotations

from app.core.config import get_settings
from app.llm.client import LLMParseTransportError
from app.llm.client import RESUME_RESPONSE_SCHEMA
from app.llm.schemas import ParsedResumeLLMResult
from app.models.enums import ResumeParseStatus
from app.students.resumes import create_text_resume_submission, parse_resume_text


def test_parse_resume_text_rules_mode_still_works(monkeypatch) -> None:
    monkeypatch.setenv("RESUME_PARSER_MODE", "rules")
    get_settings.cache_clear()

    result = parse_resume_text(
        "Test University\nMajor: Computer Science\nIntern Experience\nAI Intern\nPython SQL React"
    )

    assert result.parser_mode == "rules"
    assert result.parser_status == "ok"
    assert result.fallback_used is False
    assert result.parser_version == "rules-v1"
    assert result.parsed_payload["education"]
    assert result.parsed_payload["skills"]
    get_settings.cache_clear()


def test_parse_resume_text_hybrid_uses_llm_when_available(monkeypatch) -> None:
    monkeypatch.setenv("RESUME_PARSER_MODE", "hybrid")
    get_settings.cache_clear()

    def fake_extract_resume(_: str) -> ParsedResumeLLMResult:
        return ParsedResumeLLMResult(
            education={"school_name": "Test University", "major": "Computer Science"},
            skills=["Python", "TypeScript", "React"],
            internships=[{"title": "Frontend Intern", "detail": "Built React pages"}],
            projects=[{"title": "JobMatch", "detail": "Built with FastAPI and React"}],
            parser_notes=["resume_llm_parser"],
            confidence=0.91,
        )

    monkeypatch.setattr("app.students.resumes.extract_resume", fake_extract_resume)

    result = parse_resume_text("Any long enough resume text for llm path to run and merge successfully.")

    assert result.parser_mode == "hybrid"
    assert result.parser_status == "ok"
    assert result.fallback_used is False
    assert result.parser_version == "llm-v1"
    assert result.parsed_payload["skills"] == ["Python", "TypeScript", "React"]
    assert result.parsed_payload["internships"][0]["source"] == "llm"
    get_settings.cache_clear()


def test_parse_resume_text_hybrid_falls_back_to_rules(monkeypatch) -> None:
    monkeypatch.setenv("RESUME_PARSER_MODE", "hybrid")
    get_settings.cache_clear()

    def fake_extract_resume(_: str) -> ParsedResumeLLMResult:
        raise LLMParseTransportError("missing_openai_api_key")

    monkeypatch.setattr("app.students.resumes.extract_resume", fake_extract_resume)

    result = parse_resume_text(
        "Test University\nMajor: Computer Science\nProject\nAI Project\nPython SQL React"
    )

    assert result.parser_mode == "hybrid"
    assert result.parser_status == "fallback"
    assert result.fallback_used is True
    assert result.parser_version == "rules-v1"
    assert result.parsed_payload["education"]
    get_settings.cache_clear()


def test_create_text_resume_submission_uses_llm_parser_version(session, student_account_id, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("RESUME_PARSER_MODE", "hybrid")
    get_settings.cache_clear()

    def fake_extract_resume(_: str) -> ParsedResumeLLMResult:
        return ParsedResumeLLMResult(
            education={"school_name": "Test University", "major": "Computer Science"},
            skills=["Python", "React"],
            internships=[],
            projects=[{"title": "Project", "detail": "Detail"}],
            parser_notes=["resume_llm_parser"],
            confidence=0.89,
        )

    monkeypatch.setattr("app.students.resumes.extract_resume", fake_extract_resume)

    submission = create_text_resume_submission(
        session,
        student_account_id,
        "Test University\nMajor: Computer Science\nProject\nAI Project\nPython React FastAPI",
    )

    assert submission.parse_status is ResumeParseStatus.PARSED
    assert submission.parser_version == "llm-v1"
    assert "React" in submission.parsed_payload["skills"]
    get_settings.cache_clear()


def test_resume_response_schema_forbids_additional_properties() -> None:
    basic_info = RESUME_RESPONSE_SCHEMA["properties"]["basic_info"]
    education = RESUME_RESPONSE_SCHEMA["properties"]["education"]
    internship_item = RESUME_RESPONSE_SCHEMA["properties"]["internships"]["items"]
    low_confidence_item = RESUME_RESPONSE_SCHEMA["properties"]["low_confidence_fields"]["items"]

    assert basic_info["additionalProperties"] is False
    assert education["additionalProperties"] is False
    assert internship_item["additionalProperties"] is False
    assert low_confidence_item["additionalProperties"] is False
