from typing import Any

from opencontext_connectors.signed_cursors import decode_signed_cursor, encode_signed_cursor


def encode_cursor(
    tool: str,
    start: int,
    filters: dict[str, Any],
    *,
    secret: str,
    ttl_seconds: int,
) -> str:
    return encode_signed_cursor(
        "linkedin",
        tool,
        str(start),
        filters,
        secret=secret,
        ttl_seconds=ttl_seconds,
    )


def decode_cursor(
    cursor: str, tool: str, filters: dict[str, Any], *, secret: str
) -> int:
    payload = decode_signed_cursor(cursor, "linkedin", tool, filters, secret=secret)
    try:
        start = int(payload["token"])
    except (TypeError, ValueError) as exc:
        from opencontext_connector_sdk import ConnectorExecutionError

        raise ConnectorExecutionError("invalid_cursor", "Invalid LinkedIn cursor offset.") from exc
    if start < 0:
        from opencontext_connector_sdk import ConnectorExecutionError

        raise ConnectorExecutionError("invalid_cursor", "Invalid LinkedIn cursor offset.")
    return start
