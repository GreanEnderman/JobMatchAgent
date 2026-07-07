from __future__ import annotations

import json
import socket
from collections.abc import Mapping, Sequence
from urllib import error, request

from app.core.config import get_settings
from app.llm.schemas import ParsedPreferenceLLMResult, ParsedResumeLLMResult

PREFERENCE_EXTRACTION_SYSTEM_PROMPT = """
You are a job preference extraction engine.
Extract only information that is explicitly present in the user's text.
Do not guess missing values.
Return strict JSON only.

Target fields:
- target_cities
- target_job_types
- target_directions
- target_industries
- salary_expectation
- accept_remote
- exclusions
- confidence
- raw_summary
""".strip()

RESUME_EXTRACTION_SYSTEM_PROMPT = """
You are a resume extraction engine.
Extract only information explicitly present in the resume text.
Do not invent schools, majors, dates, skills, projects, or internships.
Return strict JSON only.

Target fields:
- basic_info
- education
- skills
- internships
- projects
- certificates
- languages
- low_confidence_fields
- parser_notes
- confidence

Rules:
- Keep strings concise and factual.
- internships and projects must be arrays of objects with title and detail.
- low_confidence_fields must be objects with name and hint.
- confidence must be a float between 0 and 1.
""".strip()

PREFERENCE_RESPONSE_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "target_cities": {"type": "array", "items": {"type": "string"}},
        "target_job_types": {"type": "array", "items": {"type": "string"}},
        "target_directions": {"type": "array", "items": {"type": "string"}},
        "target_industries": {"type": "array", "items": {"type": "string"}},
        "salary_expectation": {"type": ["string", "null"]},
        "accept_remote": {"type": ["boolean", "null"]},
        "exclusions": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
        "raw_summary": {"type": ["string", "null"]},
    },
    "required": [
        "target_cities",
        "target_job_types",
        "target_directions",
        "target_industries",
        "salary_expectation",
        "accept_remote",
        "exclusions",
        "confidence",
        "raw_summary",
    ],
}

RESUME_RESPONSE_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "basic_info": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "full_name": {"type": ["string", "null"]},
                "email": {"type": ["string", "null"]},
                "phone": {"type": ["string", "null"]},
                "location": {"type": ["string", "null"]},
                "grade": {"type": ["string", "null"]},
            },
            "required": ["full_name", "email", "phone", "location", "grade"],
        },
        "education": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "school_name": {"type": ["string", "null"]},
                "major": {"type": ["string", "null"]},
                "degree": {"type": ["string", "null"]},
                "graduation_year": {"type": ["string", "null"]},
            },
            "required": ["school_name", "major", "degree", "graduation_year"],
        },
        "skills": {"type": "array", "items": {"type": "string"}},
        "internships": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "title": {"type": "string"},
                    "detail": {"type": ["string", "null"]},
                },
                "required": ["title", "detail"],
            },
        },
        "projects": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "title": {"type": "string"},
                    "detail": {"type": ["string", "null"]},
                },
                "required": ["title", "detail"],
            },
        },
        "certificates": {"type": "array", "items": {"type": "string"}},
        "languages": {"type": "array", "items": {"type": "string"}},
        "low_confidence_fields": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "hint": {"type": "string"},
                },
                "required": ["name", "hint"],
            },
        },
        "parser_notes": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
    },
    "required": [
        "basic_info",
        "education",
        "skills",
        "internships",
        "projects",
        "certificates",
        "languages",
        "low_confidence_fields",
        "parser_notes",
        "confidence",
    ],
}


class LLMParseError(RuntimeError):
    pass


class LLMParseTimeoutError(LLMParseError):
    pass


class LLMParseTransportError(LLMParseError):
    pass


class LLMParseInvalidOutputError(LLMParseError):
    pass


def _build_request_payload(
    *,
    model: str,
    system_prompt: str,
    payload_name: str,
    schema: dict[str, object],
    input_payload: dict[str, object],
) -> dict[str, object]:
    return {
        "model": model,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]},
            {
                "role": "user",
                "content": [{"type": "input_text", "text": json.dumps(input_payload, ensure_ascii=False)}],
            },
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": payload_name,
                "schema": schema,
                "strict": True,
            }
        },
    }


def _extract_output_text(payload: Mapping[str, object]) -> str:
    direct_output = payload.get("output_text")
    if isinstance(direct_output, str) and direct_output.strip():
        return direct_output
    output_items = payload.get("output")
    if isinstance(output_items, Sequence) and not isinstance(output_items, (str, bytes, bytearray)):
        for item in output_items:
            if not isinstance(item, Mapping):
                continue
            content_items = item.get("content")
            if not isinstance(content_items, Sequence) or isinstance(content_items, (str, bytes, bytearray)):
                continue
            for content in content_items:
                if not isinstance(content, Mapping):
                    continue
                text_value = content.get("text")
                if isinstance(text_value, str) and text_value.strip():
                    return text_value
    raise LLMParseInvalidOutputError("missing_response_output_text")


def _send_request(
    *,
    request_body: dict[str, object],
    timeout_seconds: int,
) -> Mapping[str, object]:
    settings = get_settings()
    if not settings.openai_api_key:
        raise LLMParseTransportError("missing_openai_api_key")
    responses_url = settings.openai_base_url.rstrip("/") + "/responses"
    body = json.dumps(request_body, ensure_ascii=False).encode("utf-8")
    http_request = request.Request(
        responses_url,
        data=body,
        headers={
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with request.urlopen(http_request, timeout=timeout_seconds) as response:
            response_body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        details = ""
        try:
            details = exc.read().decode("utf-8", errors="ignore")
        except Exception:
            details = ""
        if exc.code in {401, 403}:
            raise LLMParseTransportError(f"openai_auth_error:{exc.code}") from exc
        raise LLMParseTransportError(f"openai_http_error:{exc.code}:{details[:200]}") from exc
    except (error.URLError, TimeoutError, socket.timeout) as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            raise LLMParseTimeoutError("openai_request_timeout") from exc
        raise LLMParseTransportError(f"openai_transport_error:{reason}") from exc
    try:
        payload = json.loads(response_body)
    except json.JSONDecodeError as exc:
        raise LLMParseInvalidOutputError("openai_response_not_json") from exc
    if not isinstance(payload, Mapping):
        raise LLMParseInvalidOutputError("openai_response_not_object")
    return payload


def extract_preference(preference_text: str) -> ParsedPreferenceLLMResult:
    settings = get_settings()
    text = preference_text.strip()[: settings.preference_parser_max_input_chars]
    if not text:
        return ParsedPreferenceLLMResult()
    payload = _send_request(
        request_body=_build_request_payload(
            model=settings.openai_model,
            system_prompt=PREFERENCE_EXTRACTION_SYSTEM_PROMPT,
            payload_name="parsed_preference",
            schema=PREFERENCE_RESPONSE_SCHEMA,
            input_payload={"preference_text": text},
        ),
        timeout_seconds=settings.preference_parser_timeout_seconds,
    )
    output_text = _extract_output_text(payload)
    try:
        return ParsedPreferenceLLMResult.model_validate_json(output_text)
    except Exception as exc:
        raise LLMParseInvalidOutputError("openai_output_schema_invalid") from exc


def extract_resume(raw_text: str) -> ParsedResumeLLMResult:
    settings = get_settings()
    text = raw_text.strip()[: settings.resume_parser_max_input_chars]
    if not text:
        return ParsedResumeLLMResult()
    payload = _send_request(
        request_body=_build_request_payload(
            model=settings.openai_model,
            system_prompt=RESUME_EXTRACTION_SYSTEM_PROMPT,
            payload_name="parsed_resume",
            schema=RESUME_RESPONSE_SCHEMA,
            input_payload={"resume_text": text},
        ),
        timeout_seconds=settings.preference_parser_timeout_seconds,
    )
    output_text = _extract_output_text(payload)
    try:
        return ParsedResumeLLMResult.model_validate_json(output_text)
    except Exception as exc:
        raise LLMParseInvalidOutputError("openai_output_schema_invalid") from exc
