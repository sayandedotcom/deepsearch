import base64
import hashlib
import hmac
import json
import time
from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError


def request_fingerprint(filters: dict[str, Any]) -> str:
    encoded = json.dumps(filters, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(encoded).hexdigest()[:32]


def encode_signed_cursor(
    connector: str,
    tool: str,
    token: str,
    filters: dict[str, Any],
    *,
    secret: str,
    ttl_seconds: int,
    **state: Any,
) -> str:
    payload = {
        "v": 1,
        "connector": connector,
        "tool": tool,
        "fingerprint": request_fingerprint(filters),
        "token": token,
        "exp": int(time.time()) + ttl_seconds,
        **state,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    body = _encode(raw)
    signature = _encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{signature}"


def decode_signed_cursor(
    cursor: str,
    connector: str,
    tool: str,
    filters: dict[str, Any],
    *,
    secret: str,
) -> dict[str, Any]:
    try:
        body, supplied_signature = cursor.split(".", 1)
        expected_signature = _encode(
            hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(supplied_signature, expected_signature):
            raise ValueError("signature mismatch")
        payload = json.loads(_decode(body))
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ConnectorExecutionError("invalid_cursor", "Invalid pagination cursor.") from exc

    if (
        not isinstance(payload, dict)
        or payload.get("v") != 1
        or payload.get("connector") != connector
        or payload.get("tool") != tool
        or payload.get("fingerprint") != request_fingerprint(filters)
        or not isinstance(payload.get("token"), str)
        or not isinstance(payload.get("exp"), int)
    ):
        raise ConnectorExecutionError("invalid_cursor", "Cursor does not match this request.")
    if payload["exp"] < int(time.time()):
        raise ConnectorExecutionError("invalid_cursor", "Pagination cursor has expired.")
    return payload


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
