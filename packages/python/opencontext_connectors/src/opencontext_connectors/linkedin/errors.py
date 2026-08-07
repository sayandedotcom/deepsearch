from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError


def provider_error(status: int, payload: Any, *, attempts: int) -> ConnectorExecutionError:
    provider_code: object | None = None
    if isinstance(payload, dict):
        provider_code = payload.get("serviceErrorCode", payload.get("code"))
    if status == 401:
        code, retryable = "token_expired", False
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
        f"LinkedIn API request failed ({code}).",
        retryable=retryable,
        details={
            "provider_status": status,
            "provider_code": provider_code,
            "attempts": attempts,
        },
    )
