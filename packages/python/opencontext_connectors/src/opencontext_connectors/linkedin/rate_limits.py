from collections.abc import Mapping

from opencontext_connector_sdk import RateLimitObservation


def parse_rate_limit(
    headers: Mapping[str, str], operation: str
) -> RateLimitObservation | None:
    used = _number(headers.get("x-ratelimit-used"))
    remaining = _number(headers.get("x-ratelimit-remaining"))
    reset = _number(headers.get("x-ratelimit-reset"))
    if used is None and remaining is None and reset is None:
        return None
    return RateLimitObservation(
        operation=operation,
        used=used,
        remaining=remaining,
        reset_after_seconds=reset,
    )


def _number(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        parsed = float(value)
    except ValueError:
        return None
    return parsed if parsed >= 0 else None
