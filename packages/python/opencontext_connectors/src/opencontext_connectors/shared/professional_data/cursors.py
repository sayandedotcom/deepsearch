from typing import Any

from opencontext_connectors.signed_cursors import decode_signed_cursor, encode_signed_cursor


def encode_cursor(
    tool: str,
    token: str,
    filters: dict[str, Any],
    *,
    provider: str,
    policy_version: str,
    secret: str,
    ttl_seconds: int,
) -> str:
    return encode_signed_cursor(
        "professional",
        tool,
        token,
        filters,
        secret=secret,
        ttl_seconds=ttl_seconds,
        provider=provider,
        policy_version=policy_version,
    )


def decode_cursor(
    cursor: str,
    tool: str,
    filters: dict[str, Any],
    *,
    provider: str,
    policy_version: str,
    secret: str,
) -> str:
    payload = decode_signed_cursor(cursor, "professional", tool, filters, secret=secret)
    if payload.get("provider") != provider or payload.get("policy_version") != policy_version:
        from opencontext_connector_sdk import ConnectorExecutionError

        raise ConnectorExecutionError("invalid_cursor", "Cursor policy or provider changed.")
    return payload["token"]
