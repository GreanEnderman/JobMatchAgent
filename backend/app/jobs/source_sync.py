from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from html import unescape
import json
import random
import re
import socket
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
import urllib.request
from urllib.request import Request

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import format_stage_log, get_logger
from app.models.enums import JobQualityStatus, JobSourceType, JobStatus, JobType
from app.models.jobs import Job

DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; jobmatch-backend/0.1)"
GREENHOUSE_ALLOWED_HOSTS = {
    "boards-api.greenhouse.io",
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "job-boards.eu.greenhouse.io",
}
ASHBY_TIMEOUT_SECONDS = 30
ASHBY_RETRIES = 2
GREENHOUSE_LIST_TIMEOUT_SECONDS = 20
GREENHOUSE_DETAIL_TIMEOUT_SECONDS = 6
logger = get_logger("jobs.source_sync")

SKILL_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bpython\b", "Python"),
    (r"\bsql\b", "SQL"),
    (r"\bjavascript\b", "JavaScript"),
    (r"\btypescript\b", "TypeScript"),
    (r"\breact\b", "React"),
    (r"\bnext\.?js\b", "Next.js"),
    (r"\bnode\.?js\b", "Node.js"),
    (r"\bfastapi\b", "FastAPI"),
    (r"\bdjango\b", "Django"),
    (r"\bflask\b", "Flask"),
    (r"\bgo(lang)?\b", "Go"),
    (r"\bjava\b", "Java"),
    (r"\bc\+\+\b", "C++"),
    (r"\bscala\b", "Scala"),
    (r"\bspark\b", "Spark"),
    (r"\baws\b", "AWS"),
    (r"\bgcp\b", "GCP"),
    (r"\bazure\b", "Azure"),
    (r"\bdocker\b", "Docker"),
    (r"\bkubernetes\b", "Kubernetes"),
    (r"\bterraform\b", "Terraform"),
    (r"\bmachine learning\b", "Machine Learning"),
    (r"\bdeep learning\b", "Deep Learning"),
    (r"\bllm(s)?\b", "LLM"),
    (r"\bnlp\b", "NLP"),
    (r"\brag\b", "RAG"),
    (r"\bpandas\b", "Pandas"),
    (r"\bnumpy\b", "NumPy"),
    (r"\bairflow\b", "Airflow"),
    (r"\btableau\b", "Tableau"),
    (r"\bpower bi\b", "Power BI"),
)


class JobSyncError(RuntimeError):
    """Raised when source sync configuration or fetching fails."""


@dataclass(frozen=True)
class JobSyncSource:
    provider: str
    name: str
    careers_url: str
    api: str | None = None


@dataclass(frozen=True)
class NormalizedSourceJob:
    provider: str
    source_name: str
    title: str
    source_url: str
    company_name: str
    location_text: str
    publish_time: datetime | None
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    salary_text: str | None = None
    description: str | None = None
    requirements_text: str | None = None
    skill_tags: list[str] = field(default_factory=list)
    job_metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class JobSyncSummary:
    sources: int
    fetched: int
    created: int
    updated: int
    skipped: int

    def to_dict(self) -> dict[str, int]:
        return {
            "sources": self.sources,
            "fetched": self.fetched,
            "created": self.created,
            "updated": self.updated,
            "skipped": self.skipped,
        }


def _fetch_json(url: str, *, timeout: int = 10) -> Any:
    request = Request(url, headers={"User-Agent": DEFAULT_USER_AGENT})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:  # pragma: no cover - exercised through service tests via stubs
        raise JobSyncError(f"HTTP {exc.code} for {url}") from exc
    except URLError as exc:  # pragma: no cover - exercised through service tests via stubs
        raise JobSyncError(f"network_error for {url}: {exc.reason}") from exc
    except (TimeoutError, socket.timeout) as exc:  # pragma: no cover - exercised through service tests via stubs
        raise JobSyncError(f"timeout for {url}") from exc


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _assert_greenhouse_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise JobSyncError(f"greenhouse requires https URL: {url}")
    if parsed.hostname not in GREENHOUSE_ALLOWED_HOSTS:
        raise JobSyncError(f"greenhouse hostname not allowed: {url}")
    return url


def _resolve_greenhouse_api(source: JobSyncSource) -> str:
    if source.api:
        return _assert_greenhouse_url(source.api)
    match = re.search(r"job-boards(?:\.eu)?\.greenhouse\.io/([^/?#]+)", source.careers_url)
    if not match:
        raise JobSyncError(f"greenhouse api not derivable for {source.name}")
    return f"https://boards-api.greenhouse.io/v1/boards/{match.group(1)}/jobs"


def _resolve_ashby_api(source: JobSyncSource) -> str:
    match = re.search(r"jobs\.ashbyhq\.com/([^/?#]+)", source.careers_url)
    if not match:
        raise JobSyncError(f"ashby api not derivable for {source.name}")
    return f"https://api.ashbyhq.com/posting-api/job-board/{match.group(1)}?includeCompensation=true"


def _annualized_compensation(payload: dict[str, Any]) -> tuple[int | None, int | None, str | None]:
    comp = payload.get("compensation")
    if not isinstance(comp, dict):
        return None, None, None
    interval_multipliers = {
        "1 HOUR": 2080,
        "1 DAY": 260,
        "1 WEEK": 52,
        "2 WEEK": 26,
        "0.5 MONTH": 24,
        "1 MONTH": 12,
        "2 MONTH": 6,
        "3 MONTH": 4,
        "6 MONTH": 2,
        "1 YEAR": 1,
    }
    multiplier = interval_multipliers.get(str(comp.get("interval") or "1 YEAR"))
    if multiplier is None:
        return None, None, None

    def normalize(value: object) -> int | None:
        if value is None or value == "":
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if number < 0:
            return None
        return int(number * multiplier)

    minimum = normalize(comp.get("minValue"))
    maximum = normalize(comp.get("maxValue"))
    if minimum is None and maximum is None:
        return None, None, None
    resolved_min = minimum if minimum is not None else maximum
    resolved_max = maximum if maximum is not None else minimum
    assert resolved_min is not None and resolved_max is not None
    return min(resolved_min, resolved_max), max(resolved_min, resolved_max), str(comp.get("currency") or "").upper() or None


def _clean_text(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _unique_strings(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = _clean_text(value)
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(text)
    return result


def _flatten_value(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (int, float, bool)):
        return [str(value)]
    if isinstance(value, dict):
        result: list[str] = []
        for key in ("value", "text", "label", "name", "title"):
            result.extend(_flatten_value(value.get(key)))
        return result
    if isinstance(value, list):
        result: list[str] = []
        for item in value:
            result.extend(_flatten_value(item))
        return result
    return [str(value)]


def _metadata_entries(payload: object) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    if not isinstance(payload, list):
        return result
    for item in payload:
        if not isinstance(item, dict):
            continue
        key = _clean_text(
            item.get("name")
            or item.get("label")
            or item.get("title")
            or item.get("question")
            or item.get("key")
        )
        if not key:
            continue
        values = _flatten_value(
            item.get("value")
            or item.get("values")
            or item.get("selectedValues")
            or item.get("answer")
            or item.get("text")
        )
        if values:
            result[key] = _unique_strings(values)
    return result


def _metadata_lookup(metadata: dict[str, list[str]], *keywords: str) -> list[str]:
    result: list[str] = []
    lowered = [keyword.lower() for keyword in keywords]
    for key, values in metadata.items():
        key_lower = key.lower()
        if any(keyword in key_lower for keyword in lowered):
            result.extend(values)
    return _unique_strings(result)


def _string_list_from_field(value: object) -> list[str]:
    return _unique_strings(_flatten_value(value))


def _html_to_text(value: str) -> str:
    text = re.sub(r"(?is)<(script|style)\b.*?>.*?</\1>", "\n", value)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)<li\b[^>]*>", "\n- ", text)
    text = re.sub(r"(?i)</(li|p|div|section|article|ul|ol|h1|h2|h3|h4|h5|h6)>", "\n", text)
    text = re.sub(r"(?i)<[^>]+>", "", text)
    text = unescape(text)
    text = text.replace("\r", "\n")
    compact: list[str] = []
    previous_blank = False
    for raw_line in text.split("\n"):
        line = _clean_text(raw_line)
        if not line:
            if compact and not previous_blank:
                compact.append("")
            previous_blank = True
            continue
        compact.append(line)
        previous_blank = False
    return "\n".join(compact).strip()


def _section_kind(heading: str) -> str | None:
    normalized = re.sub(r"[^a-z0-9 ]+", " ", heading.lower()).strip()
    if not normalized or len(normalized) > 80:
        return None
    if any(token in normalized for token in ("responsibil", "what you will do", "what you'll do", "what youll do", "in this role", "role overview")):
        return "responsibilities"
    if any(token in normalized for token in ("requirement", "qualification", "what we re looking", "what we're looking", "what we are looking", "must have", "you have")):
        return "requirements"
    if any(token in normalized for token in ("nice to have", "preferred", "bonus", "plus if", "good to have")):
        return "preferred"
    if any(token in normalized for token in ("benefit", "perk", "what we offer", "compensation", "why join")):
        return "benefits"
    if any(token in normalized for token in ("about the role", "about you", "about us", "overview", "summary", "about this role")):
        return "overview"
    return None


def _extract_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {
        "overview": [],
        "responsibilities": [],
        "requirements": [],
        "preferred": [],
        "benefits": [],
    }
    current = "overview"
    for raw_line in text.splitlines():
        line = _clean_text(raw_line)
        if not line:
            continue
        kind = _section_kind(line)
        if kind is not None:
            current = kind
            continue
        item = re.sub(r"^[\-\u2022\*\u25cf]+\s*", "", line).strip()
        if item:
            sections[current].append(item)
    return {key: _unique_strings(value) for key, value in sections.items()}


def _extract_skill_tags(*texts: str) -> list[str]:
    corpus = " ".join(text for text in texts if text).lower()
    if not corpus:
        return []
    return [label for pattern, label in SKILL_PATTERNS if re.search(pattern, corpus, flags=re.IGNORECASE)]


def _extract_district(location_text: str) -> str | None:
    parts = [part.strip() for part in location_text.split(",") if part.strip()]
    if len(parts) >= 3:
        return parts[1]
    return None


def _compose_detail_payload(
    *,
    provider: str,
    source_name: str,
    company_name: str,
    title: str,
    location_text: str,
    description_text: str,
    metadata_fields: dict[str, list[str]] | None = None,
    locations: list[str] | None = None,
    openings: str | None = None,
    benefits: list[str] | None = None,
    team: str | None = None,
    department: str | None = None,
    employment_type: str | None = None,
    workplace_type: str | None = None,
    recruiter_name: str | None = None,
    recruiter_role: str | None = None,
) -> tuple[str | None, str | None, list[str], dict[str, object]]:
    sections = _extract_sections(description_text)
    requirement_items = sections["requirements"][:6]
    preferred_items = sections["preferred"][:6]
    responsibility_items = sections["responsibilities"][:6]
    benefit_items = _unique_strings((benefits or []) + sections["benefits"])[:6]
    overview_items = sections["overview"][:4]

    description = "\n".join(item for item in overview_items + responsibility_items) or description_text
    requirements_text = "\n".join(requirement_items) or None
    skill_tags = _extract_skill_tags(description, requirements_text or "", "\n".join(preferred_items))

    recruiter: dict[str, str] | None = None
    if recruiter_name or recruiter_role:
        recruiter = {
            "name": recruiter_name or company_name,
            "role": recruiter_role or "Hiring team",
            "quote": overview_items[0] if overview_items else f"{title} hiring update",
        }

    payload: dict[str, object] = {
        "provider": provider,
        "source_name": source_name,
        "district": _extract_district(location_text),
        "locations": _unique_strings((locations or []) + ([location_text] if location_text else [])),
        "responsibilities": responsibility_items,
        "requirement_items": requirement_items,
        "preferred_items": preferred_items,
        "benefits": benefit_items,
        "team": team,
        "department": department,
        "employment_type": employment_type,
        "workplace_type": workplace_type,
        "skill_tags": skill_tags,
        "role_summary": overview_items,
    }
    if openings:
        payload["openings"] = openings
    if recruiter:
        payload["recruiter"] = recruiter
    if metadata_fields:
        payload["source_fields"] = metadata_fields
    payload["field_audit"] = sorted(
        key
        for key, value in {
            "description": description,
            "requirements": requirements_text,
            "responsibilities": responsibility_items,
            "preferred_items": preferred_items,
            "benefits": benefit_items,
            "openings": openings,
            "team": team,
            "department": department,
            "employment_type": employment_type,
            "workplace_type": workplace_type,
            "locations": payload["locations"],
            "recruiter": recruiter,
        }.items()
        if value
    )
    return description or None, requirements_text, skill_tags, payload


def _greenhouse_detail_api_url(api_url: str, job_id: object) -> str | None:
    identifier = _clean_text(job_id)
    if not identifier:
        return None
    return f"{api_url.rstrip('/')}/{identifier}?content=true"


def _fetch_greenhouse_jobs(
    source: JobSyncSource,
    progress_callback: Callable[[str], None] | None = None,
) -> list[NormalizedSourceJob]:
    api_url = _resolve_greenhouse_api(source)
    payload = _fetch_json(api_url, timeout=GREENHOUSE_LIST_TIMEOUT_SECONDS)
    jobs = payload.get("jobs") if isinstance(payload, dict) else []
    if not isinstance(jobs, list):
        return []
    result: list[NormalizedSourceJob] = []
    for item in jobs:
        if not isinstance(item, dict):
            continue
        source_url = item.get("absolute_url")
        if not isinstance(source_url, str) or not source_url.strip():
            continue

        detail_payload: dict[str, Any] = {}
        detail_url = _greenhouse_detail_api_url(api_url, item.get("id"))
        if detail_url:
            try:
                detail = _fetch_json(detail_url, timeout=GREENHOUSE_DETAIL_TIMEOUT_SECONDS)
                if isinstance(detail, dict):
                    detail_payload = detail
            except (JobSyncError, TimeoutError, socket.timeout) as exc:
                job_title = item.get("title") or "unknown_title"
                logger.warning(
                    format_stage_log(
                        "jobs.detail_fetch_failed",
                        stage="source_fetch",
                        status="warning",
                        summary=f"Greenhouse detail fetch failed for {job_title}",
                        next_action="continue_with_listing_payload",
                        source_name=source.name,
                        provider="greenhouse",
                        detail_url=detail_url,
                        error=str(exc),
                    )
                )
                if progress_callback is not None:
                    progress_callback(
                        f"Skipped Greenhouse detail for {job_title}; continuing with listing data ({exc})."
                    )
                detail_payload = {}

        metadata_fields = _metadata_entries(detail_payload.get("metadata"))
        location_text = _clean_text(
            ((item.get("location") or {}).get("name"))
            or ((detail_payload.get("location") or {}).get("name"))
        )
        greenhouse_content = _clean_text(detail_payload.get("content"))
        description_text = _html_to_text(greenhouse_content) if greenhouse_content else ""
        departments = _string_list_from_field(detail_payload.get("departments"))
        offices = _string_list_from_field(detail_payload.get("offices"))
        openings_values = _metadata_lookup(metadata_fields, "opening", "headcount", "number of hires")
        benefit_values = _metadata_lookup(metadata_fields, "benefit", "perk")
        recruiter_name = next(iter(_metadata_lookup(metadata_fields, "recruiter", "hiring manager", "contact")), None)
        description, requirements_text, skill_tags, detail_metadata = _compose_detail_payload(
            provider="greenhouse",
            source_name=source.name,
            company_name=_clean_text(detail_payload.get("company_name")) or source.name,
            title=str(item.get("title") or "").strip(),
            location_text=location_text,
            description_text=description_text,
            metadata_fields=metadata_fields,
            locations=offices,
            openings=next(iter(openings_values), None),
            benefits=benefit_values,
            team=departments[0] if departments else None,
            department=departments[1] if len(departments) > 1 else (departments[0] if departments else None),
            workplace_type="remote" if "remote" in location_text.lower() else None,
            recruiter_name=recruiter_name,
            recruiter_role="Hiring team" if recruiter_name else None,
        )
        result.append(
            NormalizedSourceJob(
                provider="greenhouse",
                source_name=source.name,
                title=str(item.get("title") or "").strip(),
                source_url=source_url,
                company_name=_clean_text(detail_payload.get("company_name")) or source.name,
                location_text=location_text,
                publish_time=_parse_iso_datetime(item.get("first_published")),
                description=description,
                requirements_text=requirements_text,
                skill_tags=skill_tags,
                job_metadata=detail_metadata,
            )
        )
    return result


def _fetch_ashby_jobs(source: JobSyncSource) -> list[NormalizedSourceJob]:
    api_url = _resolve_ashby_api(source)
    last_error: Exception | None = None
    for attempt in range(ASHBY_RETRIES + 1):
        if attempt > 0:
            backoff_ms = 1000 * (2 ** (attempt - 1)) + random.randint(0, 500)
            import time

            time.sleep(backoff_ms / 1000)
        try:
            payload = _fetch_json(api_url, timeout=ASHBY_TIMEOUT_SECONDS)
            jobs = payload.get("jobs") if isinstance(payload, dict) else []
            if not isinstance(jobs, list):
                return []
            result: list[NormalizedSourceJob] = []
            for item in jobs:
                if not isinstance(item, dict):
                    continue
                source_url = item.get("jobUrl")
                if not isinstance(source_url, str) or not source_url.strip():
                    continue
                salary_min, salary_max, salary_currency = _annualized_compensation(item)
                metadata_fields = _metadata_entries(item.get("customFields"))
                description_html = _clean_text(
                    item.get("descriptionHtml")
                    or item.get("descriptionHTML")
                    or item.get("description")
                )
                description_plain = _clean_text(
                    item.get("descriptionPlain")
                    or item.get("descriptionText")
                    or item.get("jobDescription")
                )
                description_text = _html_to_text(description_html) if description_html else description_plain
                location_text = _clean_text(item.get("location"))
                recruiter_name = _clean_text(
                    item.get("recruiterName")
                    or item.get("hiringManagerName")
                    or item.get("contactName")
                ) or next(iter(_metadata_lookup(metadata_fields, "recruiter", "hiring manager")), None)
                recruiter_role = _clean_text(
                    item.get("recruiterRole")
                    or item.get("hiringManagerTitle")
                    or item.get("contactRole")
                )
                description, requirements_text, skill_tags, detail_metadata = _compose_detail_payload(
                    provider="ashby",
                    source_name=source.name,
                    company_name=source.name,
                    title=str(item.get("title") or "").strip(),
                    location_text=location_text,
                    description_text=description_text,
                    metadata_fields=metadata_fields,
                    locations=_string_list_from_field(item.get("locations")) + _string_list_from_field(item.get("secondaryLocations")),
                    openings=_clean_text(item.get("openingCount") or item.get("headcount")) or next(
                        iter(_metadata_lookup(metadata_fields, "opening", "headcount")),
                        None,
                    ),
                    benefits=_metadata_lookup(metadata_fields, "benefit", "perk")
                    + _string_list_from_field(item.get("benefits"))
                    + _string_list_from_field(item.get("perks")),
                    team=_clean_text(item.get("team") or item.get("teamName")) or next(
                        iter(_metadata_lookup(metadata_fields, "team")),
                        None,
                    ),
                    department=_clean_text(item.get("department") or item.get("departmentName")) or next(
                        iter(_metadata_lookup(metadata_fields, "department")),
                        None,
                    ),
                    employment_type=_clean_text(item.get("employmentType") or item.get("employment_type")) or next(
                        iter(_metadata_lookup(metadata_fields, "employment")),
                        None,
                    ),
                    workplace_type=_clean_text(item.get("workplaceType") or item.get("workplace_type")) or next(
                        iter(_metadata_lookup(metadata_fields, "remote", "workplace")),
                        None,
                    ),
                    recruiter_name=recruiter_name or None,
                    recruiter_role=recruiter_role or None,
                )
                result.append(
                    NormalizedSourceJob(
                        provider="ashby",
                        source_name=source.name,
                        title=str(item.get("title") or "").strip(),
                        source_url=source_url,
                        company_name=source.name,
                        location_text=location_text,
                        publish_time=_parse_iso_datetime(item.get("publishedAt")),
                        salary_min=salary_min,
                        salary_max=salary_max,
                        salary_currency=salary_currency,
                        salary_text=_clean_text(item.get("compensationSummary")) or None,
                        description=description,
                        requirements_text=requirements_text,
                        skill_tags=skill_tags,
                        job_metadata=detail_metadata,
                    )
                )
            return result
        except JobSyncError as exc:
            last_error = exc
    assert last_error is not None
    raise last_error


def _configured_sources() -> list[JobSyncSource]:
    settings = get_settings()
    sources: list[JobSyncSource] = []
    for item in settings.job_sync_sources:
        provider = str(item.get("provider") or "").strip().lower()
        name = str(item.get("name") or "").strip()
        careers_url = str(item.get("careers_url") or "").strip()
        api = str(item.get("api") or "").strip() or None
        if provider and name and careers_url:
            sources.append(JobSyncSource(provider=provider, name=name, careers_url=careers_url, api=api))
    return [source for source in sources if source.provider in set(settings.enabled_ats_providers)]


def _infer_job_type(title: str) -> JobType:
    text = title.lower()
    if "intern" in text:
        return JobType.INTERNSHIP
    if "campus" in text or "graduate" in text or "new grad" in text:
        return JobType.CAMPUS_FULLTIME
    return JobType.FULLTIME


def _infer_seniority(title: str) -> str | None:
    text = title.lower()
    for keyword in ("principal", "staff", "senior", "lead", "manager", "junior", "intern"):
        if keyword in text:
            return "junior" if keyword == "intern" else keyword
    return None


def _extract_city_country(location_text: str) -> tuple[str | None, str | None]:
    if not location_text.strip():
        return None, None
    lowered = location_text.lower()
    known_countries = {
        "china": "China",
        "hong kong": "China",
        "usa": "USA",
        "united states": "USA",
        "singapore": "Singapore",
        "japan": "Japan",
    }
    country = next((value for key, value in known_countries.items() if key in lowered), None)
    city = location_text.split(",")[0].strip() or None
    return city, country


def _job_description(source_job: NormalizedSourceJob) -> str:
    if source_job.description:
        return source_job.description
    parts = [
        source_job.title,
        source_job.company_name,
        source_job.location_text,
        f"Source provider: {source_job.provider}",
    ]
    return " | ".join(part for part in parts if part)


def _upsert_job(session: Session, source_job: NormalizedSourceJob) -> str:
    job = session.scalar(select(Job).where(Job.source_url == source_job.source_url))
    city, country = _extract_city_country(source_job.location_text)
    if job is None:
        session.add(
            Job(
                title=source_job.title,
                company_name=source_job.company_name,
                city=city,
                country=country,
                location_text=source_job.location_text,
                is_remote="remote" in source_job.location_text.lower(),
                remote_type="remote" if "remote" in source_job.location_text.lower() else "onsite",
                description=_job_description(source_job),
                requirements=source_job.requirements_text,
                skills=list(source_job.skill_tags),
                must_have_skills=list(source_job.skill_tags),
                nice_to_have_skills=[],
                salary_min=source_job.salary_min,
                salary_max=source_job.salary_max,
                salary_currency=source_job.salary_currency,
                salary_text=source_job.salary_text,
                job_type=_infer_job_type(source_job.title),
                source_type=JobSourceType.ATS,
                source_url=source_job.source_url,
                publish_time=source_job.publish_time,
                status=JobStatus.RECRUITING,
                quality_status=JobQualityStatus.INCOMPLETE,
                inferred_seniority=_infer_seniority(source_job.title),
                inferred_domains=[],
                job_metadata={
                    "provider": source_job.provider,
                    "source_name": source_job.source_name,
                    "sync_origin": "job_sync_sources",
                    **dict(source_job.job_metadata or {}),
                },
            )
        )
        return "created"

    job.title = source_job.title
    job.company_name = source_job.company_name
    job.city = city
    job.country = country
    job.location_text = source_job.location_text
    job.is_remote = "remote" in source_job.location_text.lower()
    job.remote_type = "remote" if job.is_remote else "onsite"
    job.description = _job_description(source_job)
    job.requirements = source_job.requirements_text
    job.skills = list(source_job.skill_tags)
    job.must_have_skills = list(source_job.skill_tags)
    job.nice_to_have_skills = []
    job.salary_min = source_job.salary_min
    job.salary_max = source_job.salary_max
    job.salary_currency = source_job.salary_currency
    job.salary_text = source_job.salary_text
    job.job_type = _infer_job_type(source_job.title)
    job.publish_time = source_job.publish_time
    job.status = JobStatus.RECRUITING
    job.quality_status = JobQualityStatus.INCOMPLETE
    job.inferred_seniority = _infer_seniority(source_job.title)
    metadata = dict(job.job_metadata or {})
    metadata.update(
        {
            "provider": source_job.provider,
            "source_name": source_job.source_name,
            "sync_origin": "job_sync_sources",
            **dict(source_job.job_metadata or {}),
        }
    )
    job.job_metadata = metadata
    return "updated"


def sync_configured_jobs(
    session: Session,
    progress_callback: Callable[[str], None] | None = None,
) -> JobSyncSummary:
    sources = _configured_sources()
    logger.info(
        format_stage_log(
            "jobs.sync_started",
            stage="job_sync",
            status="started",
            summary=f"Job sync started for {len(sources)} configured sources",
            next_action="fetch_source_jobs",
            sources=len(sources),
            configured_sources=[source.name for source in sources],
        )
    )

    if progress_callback is not None:
        progress_callback(f"Starting sync for {len(sources)} configured sources.")

    fetched_jobs: list[NormalizedSourceJob] = []
    for source in sources:
        logger.info(
            format_stage_log(
                "jobs.source_fetch_started",
                stage="source_fetch",
                status="started",
                summary=f"Fetching jobs from {source.name} ({source.provider})",
                next_action="request_source_feed",
                source_name=source.name,
                provider=source.provider,
            )
        )
        if progress_callback is not None:
            progress_callback(f"Fetching jobs from {source.name} ({source.provider}).")
        if source.provider == "greenhouse":
            source_jobs = _fetch_greenhouse_jobs(source, progress_callback=progress_callback)
        elif source.provider == "ashby":
            source_jobs = _fetch_ashby_jobs(source)
        else:
            raise JobSyncError(f"unsupported provider: {source.provider}")
        fetched_jobs.extend(source_jobs)
        logger.info(
            format_stage_log(
                "jobs.source_fetch_completed",
                stage="source_fetch",
                status="ok",
                summary=f"Fetched {len(source_jobs)} jobs from {source.name}",
                next_action="upsert_jobs",
                source_name=source.name,
                provider=source.provider,
                fetched_count=len(source_jobs),
            )
        )
        if progress_callback is not None:
            progress_callback(f"Fetched {len(source_jobs)} jobs from {source.name}.")

    created = 0
    updated = 0
    skipped = 0
    for source_job in fetched_jobs:
        if not source_job.title or not source_job.source_url:
            skipped += 1
            continue
        result = _upsert_job(session, source_job)
        if result == "created":
            created += 1
        elif result == "updated":
            updated += 1
        else:
            skipped += 1
    if progress_callback is not None:
        progress_callback(f"Writing {len(fetched_jobs)} fetched jobs into the database.")
    session.flush()
    logger.info(
        format_stage_log(
            "jobs.sync_completed",
            stage="job_sync",
            status="ok",
            summary=f"Job sync completed: fetched={len(fetched_jobs)}, created={created}, updated={updated}, skipped={skipped}",
            next_action="return_sync_summary",
            sources=len(sources),
            fetched=len(fetched_jobs),
            created=created,
            updated=updated,
            skipped=skipped,
        )
    )
    if progress_callback is not None:
        progress_callback(f"Sync completed. created={created}, updated={updated}, skipped={skipped}.")
    return JobSyncSummary(
        sources=len(sources),
        fetched=len(fetched_jobs),
        created=created,
        updated=updated,
        skipped=skipped,
    )

