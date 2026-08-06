from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError


def provider_error(status: int, payload: Any, *, attempts: int = 1) -> ConnectorExecutionError:
    provider_error_name: str | None = None
    if isinstance(payload, dict):
        value = payload.get("error")
        if isinstance(value, str):
            provider_error_name = value
        elif isinstance(payload.get("reason"), str):
            provider_error_name = payload["reason"]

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
        f"Reddit API request failed ({code}).",
        retryable=retryable,
        details={
            "provider_status": status,
            "provider_error": provider_error_name,
            "attempts": attempts,
        },
    )
