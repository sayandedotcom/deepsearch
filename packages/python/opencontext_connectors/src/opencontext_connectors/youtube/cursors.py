import base64
import hashlib
import json
from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError


def request_fingerprint(filters: dict[str, Any]) -> str:
    encoded = json.dumps(filters, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(encoded).hexdigest()[:24]


def encode_cursor(tool: str, token: str, filters: dict[str, Any], **state: Any) -> str:
    payload = {"v": 1, "tool": tool, "fingerprint": request_fingerprint(filters), "token": token}
    payload.update(state)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str, tool: str, filters: dict[str, Any]) -> dict[str, Any]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        payload = json.loads(raw)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ConnectorExecutionError("invalid_input", "Invalid YouTube pagination cursor.") from exc
    if (
        not isinstance(payload, dict)
        or payload.get("v") != 1
        or payload.get("tool") != tool
        or payload.get("fingerprint") != request_fingerprint(filters)
        or not isinstance(payload.get("token"), str)
    ):
        raise ConnectorExecutionError("invalid_input", "Cursor does not match this request.")
    return payload
