from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError

_REASON_CODES: dict[str, tuple[str, bool]] = {
    "keyInvalid": ("credential_invalid", False),
    "accessNotConfigured": ("credential_invalid", False),
    "forbidden": ("permission_denied", False),
    "insufficientPermissions": ("permission_denied", False),
    "videoNotFound": ("not_found", False),
    "channelNotFound": ("not_found", False),
    "commentNotFound": ("not_found", False),
    "commentsDisabled": ("comments_disabled", False),
    "quotaExceeded": ("quota_exhausted", False),
    "dailyLimitExceeded": ("quota_exhausted", False),
    "rateLimitExceeded": ("rate_limited", True),
    "userRateLimitExceeded": ("rate_limited", True),
}


def provider_error(status: int, payload: Any, *, attempts: int = 1) -> ConnectorExecutionError:
    reason: str | None = None
    request_id: str | None = None
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            details = error.get("errors")
            if isinstance(details, list) and details and isinstance(details[0], dict):
                reason = details[0].get("reason")
            request_id = error.get("requestId")
    if reason in _REASON_CODES:
        code, retryable = _REASON_CODES[reason]
    elif status in {401, 403}:
        code, retryable = "permission_denied", False
    elif status == 404:
        code, retryable = "not_found", False
    elif status == 429:
        code, retryable = "rate_limited", True
    elif status >= 500:
        code, retryable = "upstream_unavailable", True
    else:
        code, retryable = "invalid_input", False
    return ConnectorExecutionError(
        code,
        f"YouTube API request failed ({code}).",
        retryable=retryable,
        details={
            "provider_status": status,
            "provider_reason": reason,
            "request_id": request_id,
            "attempts": attempts,
        },
    )
