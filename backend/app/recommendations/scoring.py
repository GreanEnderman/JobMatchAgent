from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from app.models.enums import RecommendationLevel
from app.models.jobs import Job
from app.models.students import StudentPreference, StudentProfile

SCORING_VERSION = "rules-vendor-v1"
EXPLANATION_VERSION = "rules-vendor-v1"

ROLE_STOPWORDS = {
    "junior", "mid", "middle", "senior", "staff", "principal", "lead", "head",
    "chief", "associate", "intern", "entry", "level", "remote", "hybrid", "onsite",
    "contract", "contractor", "freelance", "fulltime", "parttime", "permanent", "temporary",
    "internship", "role", "position", "opportunity", "team", "based", "china", "beijing",
    "shanghai", "shenzhen", "guangzhou", "hangzhou", "hong", "kong",
}
SHORT_SPECIALTY = {
    "ai",
    "ml",
    "llm",
    "api",
    "sre",
    "sdk",
    "cli",
    "gpu",
    "cpu",
    "ios",
    "qa",
    "ux",
    "ui",
    "ocr",
    "crm",
    "erp",
}
BASELINE_TOKENS = {
    "software", "engineer", "developer", "manager", "architect",
    "analyst", "designer", "consultant", "specialist", "platform", "systems",
    "services", "backend", "frontend", "full", "stack", "fullstack",
}


@dataclass(frozen=True)
class Penalty:
    code: str
    weight: float
    reason: str


@dataclass(frozen=True)
class RecommendationScore:
    score: int
    level: RecommendationLevel
    match_reasons: tuple[str, ...]
    missing_requirements: tuple[str, ...]
    risk_warnings: tuple[str, ...]
    suggested_action: str
    normalized_score: float
    recommendation_band: str
    penalties: tuple[Penalty, ...]
    matched_skills: tuple[str, ...]
    missing_must_have_skills: tuple[str, ...]


def _clean_tokens(text: str) -> list[str]:
    return [part for part in re.sub(r"[^a-z0-9\s]", " ", text.lower()).split() if part]


def role_tokens(role: str) -> list[str]:
    return [
        token
        for token in _clean_tokens(role)
        if (len(token) > 3 or token in SHORT_SPECIALTY) and token not in ROLE_STOPWORDS
    ]


def role_fuzzy_match(a: str, b: str) -> bool:
    words_a = list(dict.fromkeys(role_tokens(a)))
    words_b = list(dict.fromkeys(role_tokens(b)))
    if not words_a or not words_b:
        return False
    set_b = set(words_b)
    overlap = [word for word in words_a if word in set_b]
    if len(overlap) < 2:
        return False
    if not [word for word in overlap if word not in BASELINE_TOKENS]:
        return False
    union_size = len(set(words_a) | set(words_b))
    return (len(overlap) / union_size) >= 0.6


def _jaccard(tokens_a: list[str], tokens_b: list[str]) -> float:
    set_a = set(tokens_a)
    set_b = set(tokens_b)
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def _strings(values: list[object] | None) -> list[str]:
    result: list[str] = []
    for value in values or []:
        text = str(value).strip()
        if text and text.lower() not in {item.lower() for item in result}:
            result.append(text)
    return result


def _preference_directions(preference: StudentPreference) -> list[str]:
    directions = dict(preference.constraints or {}).get("target_directions")
    return [str(item).strip() for item in directions] if isinstance(directions, list) else []


def _recent_titles(profile: StudentProfile | None) -> list[str]:
    if profile is None:
        return []
    titles: list[str] = []
    for item in list(profile.internships or []) + list(profile.projects or []):
        if isinstance(item, dict):
            title = item.get("title") or item.get("role") or item.get("name")
            if isinstance(title, str) and title.strip():
                titles.append(title.strip())
    return titles


def _title_fit(job: Job, profile: StudentProfile | None, preference: StudentPreference) -> float:
    candidates = _recent_titles(profile) or _preference_directions(preference)
    if not candidates:
        return 0.10
    job_tokens = role_tokens(job.title)
    best = max((_jaccard(job_tokens, role_tokens(title)) for title in candidates), default=0.0)
    if best >= 0.80:
        return 1.00
    if best >= 0.60:
        return 0.85
    if best >= 0.40:
        return 0.65
    if best >= 0.20:
        return 0.35
    return 0.10


def _target_role_fit(job: Job, preference: StudentPreference) -> float:
    roles = _preference_directions(preference)
    if not roles:
        return 0.10
    job_tokens = role_tokens(job.title)
    best = max((_jaccard(job_tokens, role_tokens(role)) for role in roles), default=0.0)
    if best >= 0.85:
        return 1.00
    if best >= 0.65:
        return 0.80
    if best >= 0.45:
        return 0.60
    if best >= 0.25:
        return 0.35
    return 0.10


def _level_number(level: str | None) -> int | None:
    mapping = {
        "intern": 0,
        "junior": 1,
        "mid": 2,
        "senior": 3,
        "staff": 4,
        "lead": 4,
        "manager": 4,
        "principal": 5,
    }
    return mapping.get((level or "").lower())


def _infer_candidate_level(profile: StudentProfile | None) -> int | None:
    if profile is None:
        return None
    years = 0
    years += len(profile.internships or [])
    years += len(profile.projects or []) // 2
    if years < 1:
        return 1
    if years <= 3:
        return 2
    if years <= 6:
        return 3
    return 4


def _seniority_fit(job: Job, profile: StudentProfile | None) -> float:
    candidate_level = _infer_candidate_level(profile)
    job_level = _level_number(job.inferred_seniority)
    if candidate_level is None or job_level is None:
        return 0.55
    diff = candidate_level - job_level
    if diff == 0:
        return 1.00
    if diff == 1:
        return 0.85
    if diff == -1:
        return 0.75
    if abs(diff) == 2:
        return 0.50 if diff > 0 else 0.40
    return 0.10


def _location_fit(job: Job, preference: StudentPreference) -> float:
    remote_pref = "unknown"
    if preference.accept_remote is True:
        remote_pref = "remote_preferred"
    elif preference.accept_remote is False:
        remote_pref = "onsite_ok"

    remote_type = (job.remote_type or ("remote" if job.is_remote else "onsite") or "unknown").lower()
    grid = {
        "remote": {
            "remote_only": 1.00,
            "remote_preferred": 1.00,
            "hybrid_ok": 0.90,
            "onsite_ok": 0.80,
            "unknown": 0.75,
        },
        "hybrid": {
            "remote_only": 0.30,
            "remote_preferred": 0.65,
            "hybrid_ok": 1.00,
            "onsite_ok": 0.85,
            "unknown": 0.70,
        },
        "onsite": {
            "remote_only": 0.00,
            "remote_preferred": 0.20,
            "hybrid_ok": 0.45,
            "onsite_ok": 0.90,
            "unknown": 0.50,
        },
        "unknown": {"unknown": 0.70, "remote_preferred": 0.70, "onsite_ok": 0.60, "hybrid_ok": 0.60, "remote_only": 0.50},
    }
    return grid.get(remote_type, grid["unknown"]).get(remote_pref, 0.70)


def _salary_fit(job: Job, preference: StudentPreference) -> float:
    expectation = preference.salary_expectation or ""
    digits = [int(match) for match in re.findall(r"\d+", expectation)]
    candidate_min = digits[0] if digits else None
    if job.salary_min is None and job.salary_max is None:
        return 0.60
    if candidate_min is None:
        return 0.70
    if job.salary_max is not None and job.salary_max < candidate_min:
        return 0.00
    if job.salary_min is not None and job.salary_min >= candidate_min:
        return 0.80
    return 0.70


def _skills_sets(job: Job, profile: StudentProfile | None) -> tuple[set[str], set[str], set[str]]:
    candidate = {item.lower() for item in _strings(profile.skills if profile is not None else [])}
    job_skills = {item.lower() for item in _strings(job.skills)}
    must_have = {item.lower() for item in _strings(job.must_have_skills)}
    return candidate, job_skills, must_have


def _skills_fit(job: Job, profile: StudentProfile | None) -> tuple[float, list[str]]:
    candidate, job_skills, _ = _skills_sets(job, profile)
    matched = sorted(candidate & job_skills)
    if not job_skills:
        return 0.50, matched
    overlap = len(matched) / max(len(job_skills), 1)
    if overlap >= 0.80:
        return 1.00, matched
    if overlap >= 0.60:
        return 0.80, matched
    if overlap >= 0.40:
        return 0.60, matched
    if overlap >= 0.20:
        return 0.35, matched
    return 0.10, matched


def _must_have_coverage(job: Job, profile: StudentProfile | None) -> tuple[float, list[str]]:
    candidate, _, must_have = _skills_sets(job, profile)
    if not must_have:
        return 0.70, []
    matched = candidate & must_have
    missing = sorted(must_have - candidate)
    coverage = len(matched) / len(must_have)
    if coverage >= 1.0:
        return 1.00, missing
    if coverage >= 0.75:
        return 0.85, missing
    if coverage >= 0.50:
        return 0.60, missing
    if coverage >= 0.25:
        return 0.30, missing
    return 0.05, missing


def _proof_point_fit(job: Job, profile: StudentProfile | None) -> float:
    if profile is None or (not profile.projects and not profile.internships):
        return 0.20
    text = f"{job.title} {job.description} {job.requirements or ''}".lower()
    evidence = 0
    for item in list(profile.projects or []) + list(profile.internships or []):
        if isinstance(item, dict):
            blob = " ".join(str(value) for value in item.values()).lower()
            if any(token in text for token in role_tokens(blob)):
                evidence += 1
    if evidence >= 2:
        return 1.00
    if evidence == 1:
        return 0.75
    return 0.45


def _penalties(
    job: Job,
    preference: StudentPreference,
    *,
    title_fit: float,
    target_role_fit: float,
    location_fit: float,
    salary_fit: float,
    must_have_coverage: float,
) -> list[Penalty]:
    penalties: list[Penalty] = []
    blocked_locations = {str(item).lower() for item in dict(preference.constraints or {}).get("blocked_locations", []) if isinstance(item, str)}
    location_blob = " ".join(filter(None, [job.country, job.city, job.location_text])).lower()
    if any(token in location_blob for token in blocked_locations):
        penalties.append(Penalty("blocked_location", -1.00, "Blocked location"))
    if salary_fit == 0.00:
        penalties.append(Penalty("salary_below_minimum", -0.30, "Salary below minimum"))
    if location_fit == 0.00:
        penalties.append(Penalty("onsite_mismatch", -0.35, "Onsite mismatch"))
    if must_have_coverage <= 0.20 and len(_strings(job.must_have_skills)) >= 4:
        penalties.append(Penalty("must_have_gap_severe", -0.20, "Several must-have skills are missing"))
    if title_fit <= 0.10 and target_role_fit <= 0.10:
        penalties.append(Penalty("title_mismatch_severe", -0.20, "Severe role mismatch"))
    return penalties


def _recommendation_band(normalized_score: float, hard_reject: bool) -> str:
    if hard_reject:
        return "reject"
    if normalized_score >= 0.85:
        return "strong_apply"
    if normalized_score >= 0.70:
        return "apply"
    if normalized_score >= 0.55:
        return "consider"
    if normalized_score >= 0.35:
        return "low_priority"
    return "reject"


def _level_for_band(band: str) -> RecommendationLevel:
    mapping = {
        "strong_apply": RecommendationLevel.HIGH_MATCH,
        "apply": RecommendationLevel.WORTH_TRYING,
        "consider": RecommendationLevel.CAUTIOUS,
        "low_priority": RecommendationLevel.CAUTIOUS,
        "reject": RecommendationLevel.NOT_RECOMMENDED,
    }
    return mapping[band]


def _strengths_and_risks(
    *,
    title_fit: float,
    target_role_fit: float,
    skills_fit: float,
    must_have_coverage: float,
    salary_fit: float,
    location_fit: float,
    seniority_fit: float,
) -> tuple[list[str], list[str]]:
    strengths: list[str] = []
    risks: list[str] = []
    if title_fit >= 0.85:
        strengths.append("Strong title alignment")
    if target_role_fit >= 0.80:
        strengths.append("Direct match to target role")
    if skills_fit >= 0.80:
        strengths.append("High skill overlap")
    if must_have_coverage >= 0.85:
        strengths.append("Most required skills already covered")
    if salary_fit >= 0.90:
        strengths.append("Compensation aligns well")
    if location_fit >= 0.90:
        strengths.append("Location/remote preference aligns well")

    if seniority_fit <= 0.40:
        risks.append("Seniority mismatch")
    if location_fit <= 0.30:
        risks.append("Location or on-site expectation mismatch")
    if salary_fit <= 0.30:
        risks.append("Compensation likely below expectation")
    if must_have_coverage <= 0.30:
        risks.append("Several required skills appear missing")
    if skills_fit <= 0.35:
        risks.append("Low direct skill overlap")
    return strengths, risks


def _suggested_action(band: str) -> str:
    mapping = {
        "strong_apply": "优先投递，并在简历中突出最相关的技能和项目成果",
        "apply": "可以投递，建议补强与岗位最相关的技能表述",
        "consider": "可以谨慎尝试，先评估核心缺口是否可接受",
        "low_priority": "优先级较低，除非有额外背景支撑再投递",
        "reject": "当前不建议优先投递",
    }
    return mapping[band]


def score_job_for_student(
    *,
    preference: StudentPreference,
    profile: StudentProfile | None,
    job: Job,
    now: datetime,
) -> RecommendationScore:
    del now
    title_fit = _title_fit(job, profile, preference)
    target_role_fit = _target_role_fit(job, preference)
    seniority_fit = _seniority_fit(job, profile)
    location_fit = _location_fit(job, preference)
    salary_fit = _salary_fit(job, preference)
    skills_fit, matched_skills = _skills_fit(job, profile)
    must_have_coverage, missing_must_have = _must_have_coverage(job, profile)
    proof_point_fit = _proof_point_fit(job, profile)

    weighted_positive = (
        title_fit * 0.20
        + target_role_fit * 0.15
        + seniority_fit * 0.10
        + location_fit * 0.10
        + salary_fit * 0.10
        + skills_fit * 0.20
        + must_have_coverage * 0.10
        + proof_point_fit * 0.05
    )
    penalties = _penalties(
        job,
        preference,
        title_fit=title_fit,
        target_role_fit=target_role_fit,
        location_fit=location_fit,
        salary_fit=salary_fit,
        must_have_coverage=must_have_coverage,
    )
    penalty_score = sum(item.weight for item in penalties)
    final_normalized = max(0.0, min(1.0, weighted_positive + penalty_score))
    hard_reject = any(item.code == "blocked_location" for item in penalties) or final_normalized < 0.15
    band = _recommendation_band(final_normalized, hard_reject)
    strengths, risks = _strengths_and_risks(
        title_fit=title_fit,
        target_role_fit=target_role_fit,
        skills_fit=skills_fit,
        must_have_coverage=must_have_coverage,
        salary_fit=salary_fit,
        location_fit=location_fit,
        seniority_fit=seniority_fit,
    )
    if profile is None:
        risks.append("画像未确认，推荐解释偏保守")

    missing_requirements = list(missing_must_have)
    if not missing_requirements and profile is None:
        missing_requirements.append("候选人画像尚未确认")

    return RecommendationScore(
        score=round(final_normalized * 100),
        level=_level_for_band(band),
        match_reasons=tuple(strengths or ["规则评分已完成"]),
        missing_requirements=tuple(missing_requirements),
        risk_warnings=tuple(risks),
        suggested_action=_suggested_action(band),
        normalized_score=final_normalized,
        recommendation_band=band,
        penalties=tuple(penalties),
        matched_skills=tuple(matched_skills),
        missing_must_have_skills=tuple(missing_must_have),
    )
