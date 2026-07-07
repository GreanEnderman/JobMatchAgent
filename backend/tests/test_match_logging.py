import logging

from app.core.logging import LOGGER_NAME
from app.recommendations.service import recalculate_recommendations
from app.students.preference_parser import parse_preference_text
from app.students.preferences import upsert_student_preference
from app.students.resumes import create_text_resume_submission
from app.students.schemas import StudentPreferenceUpdateRequest


class _ListHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def test_resume_and_recommendation_logs_are_emitted(session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    logger = logging.getLogger(LOGGER_NAME)
    handler = _ListHandler()
    logger.addHandler(handler)
    create_text_resume_submission(
        session,
        student_account_id,
        "Test University\nMajor: Computer Science\nIntern Experience\nAI Intern\nPython SQL Tableau",
    )
    try:
        summary = recalculate_recommendations(session, student_account_id=student_account_id)
    finally:
        logger.removeHandler(handler)

    messages = handler.messages
    assert any("event=resume.parsed" in message for message in messages)
    assert any("stage=resume_parse" in message for message in messages)
    assert any("summary=Resume parsed via rules:" in message for message in messages)
    assert any("event=resume.submission_parsed" in message for message in messages)
    assert any("event=recommendations.jobs_loaded" in message for message in messages)
    assert any("stage=job_load" in message for message in messages)
    assert any("event=recommendations.scoring_completed" in message for message in messages)
    assert any("stage=candidate_score" in message for message in messages)
    assert any("recommended_count=" in message for message in messages)
    assert summary["candidate_count"] >= 1


def test_preference_parser_logs_are_readable(session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    logger = logging.getLogger(LOGGER_NAME)
    handler = _ListHandler()
    logger.addHandler(handler)
    try:
        parsed = parse_preference_text(
            preference_text=(
                "\u6211\u5e0c\u671b\u627e\u4e0a\u6d77\u7684\u524d\u7aef\u5b9e\u4e60\uff0c"
                "\u4f18\u5148\u4e92\u8054\u7f51\u516c\u53f8\uff0c\u4e0d\u8003\u8651\u9500\u552e\u3002"
            ),
        )
        upsert_student_preference(
            session,
            student_account_id,
            StudentPreferenceUpdateRequest(
                target_cities=parsed.parsed.target_cities,
                target_industries=parsed.parsed.target_industries,
                target_job_types=parsed.parsed.target_job_types,
                target_directions=parsed.parsed.target_directions,
                company_preferences={},
                salary_expectation=parsed.parsed.salary_expectation,
                accept_remote=parsed.parsed.accept_remote,
                constraints={
                    "preference_text": "test",
                    "parser_mode": parsed.parser_mode,
                    "parser_status": parsed.parser_status,
                    "fallback_used": parsed.fallback_used,
                    "target_directions": parsed.parsed.target_directions,
                    "exclusions": parsed.parsed.exclusions,
                    "llm_confidence": parsed.parsed.confidence,
                },
            ),
        )
    finally:
        logger.removeHandler(handler)

    messages = handler.messages
    assert any("event=preference.parse_completed" in message for message in messages)
    assert any("summary=Preference parsed by rules:" in message for message in messages)
    assert any("parsed_cities=[\u4e0a\u6d77]" in message for message in messages)
    assert any("parsed_exclusions=[sales]" in message for message in messages)
    assert any("event=preference.upserted" in message for message in messages)
    assert any("parser_status=ok" in message for message in messages)


def test_candidate_filter_logs_only_excluded_reasons(session, student_account_id) -> None:  # type: ignore[no-untyped-def]
    logger = logging.getLogger(LOGGER_NAME)
    handler = _ListHandler()
    logger.addHandler(handler)
    try:
        recalculate_recommendations(session, student_account_id=student_account_id)
    finally:
        logger.removeHandler(handler)

    filter_log = next(
        message for message in handler.messages if "event=recommendations.candidate_filter_completed" in message
    )
    assert "eligible_count=1" in filter_log
    assert "filtered_count=0" in filter_log
    assert "filter_reasons={}" in filter_log
