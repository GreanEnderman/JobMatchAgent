from __future__ import annotations

import logging
import sys
from collections.abc import Mapping, Sequence

LOGGER_NAME = "jobmatch"


def configure_logging() -> None:
    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:
        return

    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    handler = logging.StreamHandler(stream=sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    configure_logging()
    return logging.getLogger(f"{LOGGER_NAME}.{name}")


def summarize_values(values: Sequence[object] | None, *, limit: int = 5) -> list[str]:
    result: list[str] = []
    for value in values or []:
        text = str(value).strip()
        if text:
            result.append(text)
        if len(result) >= limit:
            break
    return result


def summarize_mapping(mapping: Mapping[str, object] | None, *, limit: int = 5) -> dict[str, str]:
    if mapping is None:
        return {}
    result: dict[str, str] = {}
    for key in list(mapping.keys())[:limit]:
        result[str(key)] = str(mapping[key])
    return result


def render_log_value(value: object) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (list, tuple, set)):
        return "[" + ", ".join(str(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{sub_key}={sub_value}" for sub_key, sub_value in value.items()) + "}"
    return str(value)


def format_log(event: str, **fields: object) -> str:
    parts = [f"event={event}"]
    for key, value in fields.items():
        if value is None:
            continue
        rendered = render_log_value(value)
        parts.append(f"{key}={rendered}")
    return "MATCH_FLOW | " + " | ".join(parts)


def format_stage_log(
    event: str,
    *,
    stage: str,
    status: str,
    summary: str,
    next_action: str | None = None,
    **fields: object,
) -> str:
    ordered_fields: dict[str, object] = {
        "stage": stage,
        "status": status,
        "summary": summary,
    }
    if next_action is not None:
        ordered_fields["next_action"] = next_action
    ordered_fields.update(fields)
    return format_log(event, **ordered_fields)
