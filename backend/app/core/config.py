from functools import lru_cache
import json

from pydantic import Field, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class SettingsError(RuntimeError):
    """Raised when required environment configuration is missing."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="local", alias="APP_ENV")
    database_url: str | None = Field(default="sqlite:///./jobmatch.db", alias="DATABASE_URL")
    enabled_ats_providers_raw: str = Field(
        default="greenhouse,ashby",
        alias="ENABLED_ATS_PROVIDERS",
    )
    job_sync_sources: tuple[dict[str, object], ...] = Field(default=(), alias="JOB_SYNC_SOURCES")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_base_url: str = Field(default="https://api.openai.com/v1", alias="OPENAI_BASE_URL")
    openai_model: str = Field(default="gpt-5.4-mini", alias="OPENAI_MODEL")
    preference_parser_mode: str = Field(default="rules", alias="PREFERENCE_PARSER_MODE")
    resume_parser_mode: str = Field(default="rules", alias="RESUME_PARSER_MODE")
    preference_parser_timeout_seconds: int = Field(
        default=10,
        alias="PREFERENCE_PARSER_TIMEOUT_SECONDS",
    )
    preference_parser_max_input_chars: int = Field(
        default=2000,
        alias="PREFERENCE_PARSER_MAX_INPUT_CHARS",
    )
    resume_parser_max_input_chars: int = Field(
        default=4000,
        alias="RESUME_PARSER_MAX_INPUT_CHARS",
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_job_sync_sources(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        raw = data.get("JOB_SYNC_SOURCES")
        if raw is None:
            return data
        if isinstance(raw, str):
            parsed = json.loads(raw)
            if not isinstance(parsed, list):
                raise ValueError("JOB_SYNC_SOURCES must be a JSON array")
            data["JOB_SYNC_SOURCES"] = tuple(
                item for item in parsed if isinstance(item, dict)
            )
        return data

    @model_validator(mode="after")
    def validate_required_external_config(self) -> "Settings":
        if self.app_env == "local":
            if self.preference_parser_mode not in {"rules", "llm", "hybrid"}:
                raise ValueError(
                    "PREFERENCE_PARSER_MODE must be one of: rules, llm, hybrid"
                )
            if self.resume_parser_mode not in {"rules", "llm", "hybrid"}:
                raise ValueError(
                    "RESUME_PARSER_MODE must be one of: rules, llm, hybrid"
                )
            return self
        if not self.database_url:
            raise ValueError("Missing required environment variables: DATABASE_URL")
        if self.preference_parser_mode not in {"rules", "llm", "hybrid"}:
            raise ValueError("PREFERENCE_PARSER_MODE must be one of: rules, llm, hybrid")
        if self.resume_parser_mode not in {"rules", "llm", "hybrid"}:
            raise ValueError("RESUME_PARSER_MODE must be one of: rules, llm, hybrid")
        return self

    @property
    def enabled_ats_providers(self) -> tuple[str, ...]:
        return tuple(
            part.strip().lower()
            for part in self.enabled_ats_providers_raw.split(",")
            if part.strip()
        )


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        raise SettingsError(str(exc)) from exc
