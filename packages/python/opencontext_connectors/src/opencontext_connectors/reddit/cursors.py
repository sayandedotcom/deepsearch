import base64
import hashlib
import json
from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError


def request_fingerprint(filters: dict[str, Any]) -> str:
    encoded = json.dumps(filters, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(encoded).hexdigest()[:24]


def encode_listing_cursor(tool: str, after: str, filters: dict[str, Any]) -> str:
    return _encode(
        {
            "v": 1,
            "kind": "listing",
            "tool": tool,
            "fingerprint": request_fingerprint(filters),
            "after": after,
        }
    )


def decode_listing_cursor(cursor: str, tool: str, filters: dict[str, Any]) -> str:
    payload = _decode(cursor)
    if (
        payload.get("v") != 1
        or payload.get("kind") != "listing"
        or payload.get("tool") != tool
        or payload.get("fingerprint") != request_fingerprint(filters)
        or not isinstance(payload.get("after"), str)
    ):
        raise ConnectorExecutionError("invalid_input", "Cursor does not match this request.")
    return payload["after"]


def encode_comment_cursor(
    *,
    link_id: str,
    children: list[str],
    sort: str,
    depth: int | None,
    include_over_18: bool,
) -> str:
    state = {
        "link_id": link_id,
        "children": children,
        "sort": sort,
        "depth": depth,
        "include_over_18": include_over_18,
    }
    return _encode(
        {
            "v": 1,
            "kind": "comment",
            "tool": "reddit_get_more_comments",
            "fingerprint": request_fingerprint(state),
            **state,
        }
    )


def decode_comment_cursor(cursor: str) -> dict[str, Any]:
    payload = _decode(cursor)
    state = {
        "link_id": payload.get("link_id"),
        "children": payload.get("children"),
        "sort": payload.get("sort"),
        "depth": payload.get("depth"),
        "include_over_18": payload.get("include_over_18"),
    }
    children = state["children"]
    if (
        payload.get("v") != 1
        or payload.get("kind") != "comment"
        or payload.get("tool") != "reddit_get_more_comments"
        or payload.get("fingerprint") != request_fingerprint(state)
        or not isinstance(state["link_id"], str)
        or not isinstance(children, list)
        or not 1 <= len(children) <= 100
        or not all(isinstance(child, str) and child for child in children)
        or not isinstance(state["sort"], str)
        or (state["depth"] is not None and not isinstance(state["depth"], int))
        or not isinstance(state["include_over_18"], bool)
    ):
        raise ConnectorExecutionError("invalid_input", "Invalid Reddit comment cursor.")
    return state


def _encode(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode(cursor: str) -> dict[str, Any]:
    if not isinstance(cursor, str) or not cursor:
        raise ConnectorExecutionError("invalid_input", "A valid Reddit cursor is required.")
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        payload = json.loads(raw)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ConnectorExecutionError("invalid_input", "Invalid Reddit cursor.") from exc
    if not isinstance(payload, dict):
        raise ConnectorExecutionError("invalid_input", "Invalid Reddit cursor.")
    return payload
