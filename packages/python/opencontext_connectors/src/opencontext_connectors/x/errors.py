from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError


def provider_error(status: int, payload: Any, *, attempts: int = 1) -> ConnectorExecutionError:
    title: str | None = None
    detail: str | None = None
    provider_type: str | None = None
    if isinstance(payload, dict):
        errors = payload.get("errors")
        if isinstance(errors, list) and errors and isinstance(errors[0], dict):
            title = _string(errors[0].get("title"))
            detail = _string(errors[0].get("detail"))
            provider_type = _string(errors[0].get("type"))
        elif isinstance(payload.get("title"), str):
            title = payload.get("title")
            detail = _string(payload.get("detail"))
            provider_type = _string(payload.get("type"))
    if status == 401:
        code, retryable = "credential_invalid", False
    elif status == 403:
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
        f"X API request failed ({code}).",
        retryable=retryable,
        details={
            "provider_status": status,
            "provider_title": title,
            "provider_detail": detail,
            "provider_type": provider_type,
            "attempts": attempts,
        },
    )


def _string(value: Any) -> str | None:
    return value if isinstance(value, str) else None
