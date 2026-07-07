from __future__ import annotations

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.enums import JobSourceType, JobStatus
from app.models.jobs import Job

CHINA_LOCATION_KEYWORDS = {
    "china",
    "prc",
    "mainland china",
    "中国",
    "beijing",
    "北京",
    "shanghai",
    "上海",
    "shenzhen",
    "深圳",
    "guangzhou",
    "广州",
    "hangzhou",
    "杭州",
    "hong kong",
    "香港",
    "remote - china",
    "china remote",
    "中国远程",
}

ATS_PROVIDER_PATTERNS = {
    "greenhouse": ("greenhouse.io", "boards.greenhouse.io"),
    "ashby": ("ashbyhq.com",),
    "lever": ("jobs.lever.co", "api.lever.co"),
}


def job_is_china_ats(job: Job) -> bool:
    if job.source_type is not JobSourceType.ATS:
        return False
    haystack = " ".join(filter(None, [job.country, job.city, job.location_text, job.source_url])).lower()
    return any(keyword in haystack for keyword in CHINA_LOCATION_KEYWORDS)


def _infer_ats_provider(job: Job) -> str | None:
    source_url = (job.source_url or "").strip().lower()
    for provider, patterns in ATS_PROVIDER_PATTERNS.items():
        if any(pattern in source_url for pattern in patterns):
            return provider
    return None


def job_has_enabled_ats_provider(job: Job) -> bool:
    if job.source_type is not JobSourceType.ATS:
        return True
    enabled = set(get_settings().enabled_ats_providers)
    provider = _infer_ats_provider(job)
    return provider in enabled if provider is not None else False


def build_student_visible_jobs_query() -> Select[tuple[Job]]:
    return select(Job).where(Job.status.in_([JobStatus.RECRUITING, JobStatus.CLOSING_SOON]))


def list_student_visible_jobs(session: Session, *, limit: int = 200) -> list[Job]:
    return [
        job
        for job in session.scalars(build_student_visible_jobs_query().limit(limit))
        if job_has_enabled_ats_provider(job)
    ]
