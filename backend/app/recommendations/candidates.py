from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.models.base import ensure_utc
from app.models.jobs import Job
from app.models.students import StudentPreference, StudentProfile
from app.models.users import StudentAccount


@dataclass(frozen=True)
class CandidateDecision:
    included: bool
    reasons: tuple[str, ...]


def evaluate_candidate_job(
    _account: StudentAccount,
    preference: StudentPreference,
    profile: StudentProfile | None,
    job: Job,
    *,
    now: datetime,
) -> CandidateDecision:
    del profile
    reasons: list[str] = []

    preferred_job_types = {str(value).strip().lower() for value in preference.target_job_types}
    if preferred_job_types and job.job_type.value.lower() not in preferred_job_types:
        reasons.append("job_type_mismatch")

    deadline = ensure_utc(job.deadline) if job.deadline is not None else None
    if deadline is not None and deadline < now:
        return CandidateDecision(included=False, reasons=("deadline_passed",))

    return CandidateDecision(included=True, reasons=tuple(reasons))
