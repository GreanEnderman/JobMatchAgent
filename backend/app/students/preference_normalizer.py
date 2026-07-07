from __future__ import annotations

from pydantic import BaseModel, Field

from app.llm.schemas import ParsedPreferenceLLMResult

CITY_ALIASES = {
    "shanghai": "\u4e0a\u6d77",
    "\u4e0a\u6d77": "\u4e0a\u6d77",
    "hangzhou": "\u676d\u5dde",
    "\u676d\u5dde": "\u676d\u5dde",
    "beijing": "\u5317\u4eac",
    "\u5317\u4eac": "\u5317\u4eac",
    "shenzhen": "\u6df1\u5733",
    "\u6df1\u5733": "\u6df1\u5733",
    "guangzhou": "\u5e7f\u5dde",
    "\u5e7f\u5dde": "\u5e7f\u5dde",
    "hong kong": "\u9999\u6e2f",
    "hongkong": "\u9999\u6e2f",
    "\u9999\u6e2f": "\u9999\u6e2f",
}

JOB_TYPE_ALIASES = {
    "\u5b9e\u4e60": "internship",
    "\u65e5\u5e38\u5b9e\u4e60": "internship",
    "\u6691\u671f\u5b9e\u4e60": "internship",
    "intern": "internship",
    "internship": "internship",
    "\u5168\u804c": "fulltime",
    "\u6b63\u5f0f": "fulltime",
    "fulltime": "fulltime",
    "full-time": "fulltime",
    "\u6821\u62db\u5168\u804c": "campus_fulltime",
    "\u6821\u62db": "campus_fulltime",
    "\u5e94\u5c4a\u5168\u804c": "campus_fulltime",
    "\u517c\u804c": "part_time",
    "part-time": "part_time",
}

DIRECTION_ALIASES = {
    "\u524d\u7aef": "frontend",
    "\u524d\u7aef\u5f00\u53d1": "frontend",
    "frontend": "frontend",
    "web\u524d\u7aef": "frontend",
    "\u540e\u7aef": "backend",
    "\u540e\u7aef\u5f00\u53d1": "backend",
    "backend": "backend",
    "\u5168\u6808": "fullstack",
    "fullstack": "fullstack",
    "\u6d4b\u8bd5": "qa",
    "qa": "qa",
    "\u6570\u636e\u5206\u6790": "data_analyst",
    "data analyst": "data_analyst",
    "\u7b97\u6cd5": "algorithm",
    "\u7b97\u6cd5\u5de5\u7a0b\u5e08": "algorithm",
    "ai engineer": "algorithm",
    "ml engineer": "ml_engineer",
    "\u673a\u5668\u5b66\u4e60": "ml_engineer",
    "\u4ea7\u54c1\u7ecf\u7406": "product_manager",
    "\u4ea7\u54c1": "product_manager",
    "\u4ea7\u54c1\u8fd0\u8425": "product_ops",
    "\u8fd0\u8425": "operations",
    "\u589e\u957f\u8fd0\u8425": "growth_ops",
    "\u5546\u4e1a\u5206\u6790": "business_analyst",
    "business analyst": "business_analyst",
}

INDUSTRY_ALIASES = {
    "\u4e92\u8054\u7f51": "internet",
    "internet": "internet",
    "ai": "ai",
    "\u4eba\u5de5\u667a\u80fd": "ai",
    "\u5927\u6a21\u578b": "ai",
    "\u91d1\u878d\u79d1\u6280": "fintech",
    "\u7535\u5546": "ecommerce",
    "\u6559\u80b2": "education",
    "\u6e38\u620f": "gaming",
    "\u4f01\u4e1a\u670d\u52a1": "enterprise_software",
    "to b": "enterprise_software",
    "\u533b\u7597": "healthcare",
}

EXCLUSION_ALIASES = {
    "\u9500\u552e": "sales",
    "\u7eaf\u9500\u552e": "sales",
    "\u957f\u671f\u51fa\u5dee": "long_travel",
    "\u9ad8\u9891\u51fa\u5dee": "long_travel",
    "\u591c\u73ed": "night_shift",
    "\u5916\u5305": "outsourcing",
    "\u5c0f\u516c\u53f8": "small_company",
    "996": "996",
    "\u7eaf\u5ba2\u670d": "pure_support",
    "\u7eaf\u652f\u6301": "pure_support",
}


class ParsedPreferenceNormalized(BaseModel):
    target_cities: list[str] = Field(default_factory=list)
    target_job_types: list[str] = Field(default_factory=list)
    target_directions: list[str] = Field(default_factory=list)
    target_industries: list[str] = Field(default_factory=list)
    salary_expectation: str | None = None
    accept_remote: bool | None = None
    exclusions: list[str] = Field(default_factory=list)
    confidence: float | None = None


def _normalize_list(values: list[str], mapping: dict[str, str]) -> list[str]:
    result: list[str] = []
    for value in values:
        normalized = mapping.get(value.strip().lower())
        if normalized and normalized not in result:
            result.append(normalized)
    return result


def normalize_parsed_preference(parsed: ParsedPreferenceLLMResult) -> ParsedPreferenceNormalized:
    directions = _normalize_list(parsed.target_directions, DIRECTION_ALIASES)
    if "product_ops" in directions and "operations" in directions:
        directions = [item for item in directions if item != "operations"]
    if "product_ops" in directions and "product_manager" in directions:
        directions = [item for item in directions if item != "product_manager"]

    return ParsedPreferenceNormalized(
        target_cities=_normalize_list(parsed.target_cities, CITY_ALIASES),
        target_job_types=_normalize_list(parsed.target_job_types, JOB_TYPE_ALIASES),
        target_directions=directions,
        target_industries=_normalize_list(parsed.target_industries, INDUSTRY_ALIASES),
        salary_expectation=parsed.salary_expectation.strip() if parsed.salary_expectation else None,
        accept_remote=parsed.accept_remote,
        exclusions=_normalize_list(parsed.exclusions, EXCLUSION_ALIASES),
        confidence=parsed.confidence,
    )
