from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError


def provider_error(status: int, payload: Any, *, attempts: int = 1) -> ConnectorExecutionError:
    provider_type: str | None = None
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict) and isinstance(error.get("type"), str):
            provider_type = error["type"]
        elif isinstance(error, str):
            provider_type = error

    if status == 401:
        code, retryable = "credential_invalid", False
    elif status == 402 or provider_type == "insufficient_credits":
        code, retryable = "credits_exhausted", False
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
        f"Crustdata API request failed ({code}).",
        retryable=retryable,
        details={
            "provider_status": status,
            "provider_error_type": provider_type,
            "attempts": attempts,
        },
    )
