from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import format_stage_log, get_logger, summarize_mapping, summarize_values
from app.llm.client import LLMParseError, LLMParseInvalidOutputError, extract_resume
from app.llm.schemas import ParsedResumeLLMResult
from app.models.enums import ResumeParseStatus, ResumeSubmissionSourceType
from app.models.students import ResumeSubmission
from app.students.preferences import StudentServiceError, get_student_account_or_raise

RESUME_PARSER_VERSION = "rules-v1"
RESUME_LLM_PARSER_VERSION = "llm-v1"
logger = get_logger("students.resumes")

SKILL_KEYWORDS = (
    "Python",
    "SQL",
    "Excel",
    "Tableau",
    "React",
    "Java",
    "Pandas",
    "Power BI",
    "\u6570\u636e\u5206\u6790",
    "\u5546\u4e1a\u5206\u6790",
    "\u4ea7\u54c1\u7ecf\u7406",
    "\u7528\u6237\u7814\u7a76",
)


@dataclass(frozen=True)
class ResumeParseResult:
    parsed_payload: dict[str, object]
    parser_mode: str
    parser_status: str
    fallback_used: bool
    parser_version: str


def _unique_preserve_order(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        if value and value not in result:
            result.append(value)
    return result


def _extract_skills(text: str) -> list[str]:
    lowered = text.lower()
    matches = [skill for skill in SKILL_KEYWORDS if skill.lower() in lowered or skill in text]
    return _unique_preserve_order(matches)


def _extract_sections(text: str, section_keywords: tuple[str, ...]) -> list[dict[str, object]]:
    sections: list[dict[str, object]] = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for index, line in enumerate(lines):
        if not any(keyword in line for keyword in section_keywords):
            continue
        detail_lines = lines[index + 1 : index + 4]
        sections.append({"title": line[:120], "detail": " ".join(detail_lines)[:500], "source": "rules"})
    return sections[:5]


def _extract_education(text: str) -> dict[str, object]:
    education: dict[str, object] = {}
    school_match = re.search(r"([\u4e00-\u9fa5A-Za-z ]+(\u5927\u5b66|\u5b66\u9662|University|College))", text)
    if school_match:
        education["school_name"] = school_match.group(1).strip()
    major_match = re.search(r"(\u4e13\u4e1a|Major)[:\uff1a ]+([\u4e00-\u9fa5A-Za-z ]{2,40})", text)
    if major_match:
        education["major"] = major_match.group(2).strip()
    return education


def _rules_parse_resume_text(raw_text: str) -> dict[str, object]:
    text = raw_text.strip()
    if len(text) < 30:
        raise StudentServiceError("resume_text_required")

    skills = _extract_skills(text)
    education = _extract_education(text)
    internships = _extract_sections(text, ("\u5b9e\u4e60", "\u5de5\u4f5c\u7ecf\u5386", "Intern", "Experience"))
    projects = _extract_sections(text, ("\u9879\u76ee", "Project", "\u4f5c\u54c1"))
    low_confidence_fields: list[dict[str, object]] = []
    if not education.get("school_name"):
        low_confidence_fields.append({"name": "school_name", "hint": "school not confidently detected"})
    if not skills:
        low_confidence_fields.append({"name": "skills", "hint": "no common skills detected"})

    return {
        "basic_info": {},
        "education": education,
        "skills": skills,
        "internships": internships,
        "projects": projects,
        "certificates": [],
        "languages": [],
        "low_confidence_fields": low_confidence_fields,
        "parser_notes": ["rules_v1_keyword_parser"],
    }


def _normalize_resume_llm_result(parsed: ParsedResumeLLMResult) -> dict[str, object]:
    def _clean_items(items: list[dict[str, object]]) -> list[dict[str, object]]:
        cleaned: list[dict[str, object]] = []
        for item in items:
            title = str(item.get("title") or "").strip()
            detail = str(item.get("detail") or "").strip() or None
            if title:
                cleaned.append({"title": title[:120], "detail": detail, "source": "llm"})
        return cleaned[:5]

    return {
        "basic_info": dict(parsed.basic_info or {}),
        "education": dict(parsed.education or {}),
        "skills": _unique_preserve_order([str(skill).strip() for skill in parsed.skills if str(skill).strip()]),
        "internships": _clean_items(list(parsed.internships or [])),
        "projects": _clean_items(list(parsed.projects or [])),
        "certificates": _unique_preserve_order([str(item).strip() for item in parsed.certificates if str(item).strip()]),
        "languages": _unique_preserve_order([str(item).strip() for item in parsed.languages if str(item).strip()]),
        "low_confidence_fields": [
            {"name": str(item.get("name") or "").strip(), "hint": str(item.get("hint") or "").strip()}
            for item in parsed.low_confidence_fields
            if str(item.get("name") or "").strip()
        ],
        "parser_notes": _unique_preserve_order(
            [str(item).strip() for item in parsed.parser_notes if str(item).strip()]
        ),
    }


def _merge_resume_payload(llm_payload: dict[str, object], rules_payload: dict[str, object]) -> dict[str, object]:
    merged = dict(rules_payload)
    for key in ("basic_info", "education"):
        llm_value = llm_payload.get(key)
        rules_value = rules_payload.get(key)
        if isinstance(llm_value, dict) and llm_value:
            merged[key] = dict(rules_value or {}) | dict(llm_value)
    for key in ("skills", "internships", "projects", "certificates", "languages"):
        llm_value = llm_payload.get(key)
        if isinstance(llm_value, list) and llm_value:
            merged[key] = llm_value
    llm_low_confidence = llm_payload.get("low_confidence_fields")
    if isinstance(llm_low_confidence, list):
        merged["low_confidence_fields"] = llm_low_confidence
    notes = []
    for source in (rules_payload.get("parser_notes"), llm_payload.get("parser_notes")):
        if isinstance(source, list):
            for item in source:
                text = str(item).strip()
                if text and text not in notes:
                    notes.append(text)
    merged["parser_notes"] = notes
    return merged


def _result_summary(result: ResumeParseResult) -> str:
    payload = result.parsed_payload
    skills = payload.get("skills")
    internships = payload.get("internships")
    projects = payload.get("projects")
    education = payload.get("education")
    return (
        f"Resume parsed via {result.parser_mode}"
        f"{' with fallback' if result.fallback_used else ''}: "
        f"skills={len(skills) if isinstance(skills, list) else 0}, "
        f"internships={len(internships) if isinstance(internships, list) else 0}, "
        f"projects={len(projects) if isinstance(projects, list) else 0}, "
        f"school_detected={'yes' if isinstance(education, dict) and bool(education.get('school_name')) else 'no'}"
    )


def parse_resume_text(raw_text: str) -> ResumeParseResult:
    settings = get_settings()
    mode = settings.resume_parser_mode
    text = raw_text.strip()
    logger.info(
        format_stage_log(
            "resume.parse_started",
            stage="resume_parse",
            status="started",
            summary="Resume parsing started",
            next_action="run_rules_or_llm_parser",
            parser_mode=mode,
            raw_text_length=len(text),
        )
    )
    rules_payload = _rules_parse_resume_text(raw_text)

    if mode == "rules":
        result = ResumeParseResult(
            parsed_payload=rules_payload,
            parser_mode=mode,
            parser_status="ok",
            fallback_used=False,
            parser_version=RESUME_PARSER_VERSION,
        )
    else:
        try:
            llm_raw = extract_resume(raw_text)
            if llm_raw.confidence is not None and llm_raw.confidence < 0.30:
                raise LLMParseInvalidOutputError("llm_confidence_below_threshold")
            llm_payload = _normalize_resume_llm_result(llm_raw)
            parser_status = "ok"
            fallback_used = False
            parser_version = RESUME_LLM_PARSER_VERSION
        except LLMParseError as exc:
            logger.warning(
                format_stage_log(
                    "resume.parse_fallback",
                    stage="resume_parse",
                    status="warning",
                    summary="LLM resume parse failed, fell back to rules parser",
                    next_action="continue_with_rules_result",
                    parser_mode=mode,
                    parser_status="fallback",
                    fallback_used=True,
                    error=str(exc),
                )
            )
            llm_payload = {}
            parser_status = "fallback"
            fallback_used = True
            parser_version = RESUME_PARSER_VERSION

        result = ResumeParseResult(
            parsed_payload=_merge_resume_payload(llm_payload, rules_payload),
            parser_mode=mode,
            parser_status=parser_status,
            fallback_used=fallback_used,
            parser_version=parser_version,
        )

    logger.info(
        format_stage_log(
            "resume.parsed",
            stage="resume_parse",
            status=result.parser_status,
            summary=_result_summary(result),
            next_action="persist_resume_submission",
            parser_mode=result.parser_mode,
            parser_status=result.parser_status,
            fallback_used=result.fallback_used,
            parser_version=result.parser_version,
            raw_text_length=len(text),
            extracted_school=(
                result.parsed_payload.get("education", {}).get("school_name")
                if isinstance(result.parsed_payload.get("education"), dict)
                else None
            ),
            extracted_major=(
                result.parsed_payload.get("education", {}).get("major")
                if isinstance(result.parsed_payload.get("education"), dict)
                else None
            ),
            skills=summarize_values(
                result.parsed_payload.get("skills") if isinstance(result.parsed_payload.get("skills"), list) else None
            ),
            internships_count=len(result.parsed_payload.get("internships", []))
            if isinstance(result.parsed_payload.get("internships"), list)
            else 0,
            projects_count=len(result.parsed_payload.get("projects", []))
            if isinstance(result.parsed_payload.get("projects"), list)
            else 0,
            low_confidence_fields=summarize_values(
                [
                    item.get("name")
                    for item in result.parsed_payload.get("low_confidence_fields", [])
                    if isinstance(item, dict)
                ]
                if isinstance(result.parsed_payload.get("low_confidence_fields"), list)
                else None
            ),
            parser_notes=summarize_values(
                result.parsed_payload.get("parser_notes")
                if isinstance(result.parsed_payload.get("parser_notes"), list)
                else None
            ),
        )
    )
    return result


def create_text_resume_submission(
    session: Session,
    student_account_id: UUID,
    raw_text: str,
) -> ResumeSubmission:
    get_student_account_or_raise(session, student_account_id)
    submission = ResumeSubmission(
        student_account_id=student_account_id,
        source_type=ResumeSubmissionSourceType.PASTED_TEXT,
        raw_text=raw_text,
        parse_status=ResumeParseStatus.PENDING,
        parsed_payload={},
        confirmed_payload={},
        parser_version=RESUME_PARSER_VERSION,
    )
    session.add(submission)
    try:
        parse_result = parse_resume_text(raw_text)
        submission.parsed_payload = parse_result.parsed_payload
        submission.parse_status = ResumeParseStatus.PARSED
        submission.error_message = None
        submission.parser_version = parse_result.parser_version
        logger.info(
            format_stage_log(
                "resume.submission_parsed",
                stage="resume_store",
                status=parse_result.parser_status,
                summary=(
                    "Resume submission stored with parsed payload: "
                    f"sections={len(submission.parsed_payload.keys())}, "
                    f"skills={len(submission.parsed_payload.get('skills', [])) if isinstance(submission.parsed_payload.get('skills'), list) else 0}"
                ),
                next_action="recommendation_recalculation",
                student_account_id=student_account_id,
                submission_id=submission.id,
                parser_mode=parse_result.parser_mode,
                parser_status=parse_result.parser_status,
                fallback_used=parse_result.fallback_used,
                parser_version=submission.parser_version,
                parse_status=submission.parse_status.value,
                raw_text_length=len(raw_text.strip()),
                parsed_sections=summarize_values(submission.parsed_payload.keys()),
                education=summarize_mapping(
                    submission.parsed_payload.get("education")
                    if isinstance(submission.parsed_payload.get("education"), dict)
                    else None
                ),
                skills=summarize_values(
                    submission.parsed_payload.get("skills")
                    if isinstance(submission.parsed_payload.get("skills"), list)
                    else None
                ),
            )
        )
    except StudentServiceError as exc:
        submission.parse_status = ResumeParseStatus.FAILED
        submission.error_message = str(exc)
        logger.warning(
            format_stage_log(
                "resume.submission_failed",
                stage="resume_store",
                status="failed",
                summary="Resume submission created but parsing failed",
                next_action="check_parser_input_or_rules",
                student_account_id=student_account_id,
                submission_id=submission.id,
                parser_version=submission.parser_version,
                parse_status=submission.parse_status.value,
                raw_text_length=len(raw_text.strip()),
                error=submission.error_message,
            )
        )
    session.flush()
    return submission


def get_latest_resume_submission(session: Session, student_account_id: UUID) -> ResumeSubmission | None:
    get_student_account_or_raise(session, student_account_id)
    return session.scalar(
        select(ResumeSubmission)
        .where(ResumeSubmission.student_account_id == student_account_id)
        .order_by(desc(ResumeSubmission.created_at))
        .limit(1)
    )


def get_resume_submission_or_raise(session: Session, submission_id: UUID) -> ResumeSubmission:
    submission = session.get(ResumeSubmission, submission_id)
    if submission is None:
        raise StudentServiceError("resume_submission_not_found")
    return submission
