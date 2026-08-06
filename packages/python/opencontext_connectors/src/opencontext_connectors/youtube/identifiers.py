import re
from urllib.parse import parse_qs, unquote, urlparse

from opencontext_connector_sdk import ConnectorExecutionError

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
_HANDLE = re.compile(r"^@[A-Za-z0-9._-]{3,30}$")
_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}


def parse_video_id(value: str) -> str:
    if not isinstance(value, str):
        raise ConnectorExecutionError("invalid_input", "Invalid YouTube video reference.")
    value = value.strip()
    if _VIDEO_ID.fullmatch(value):
        return value
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
        raise ConnectorExecutionError("invalid_input", "Invalid YouTube video URL.")
    host = (parsed.hostname or "").lower()
    candidate: str | None = None
    if host in {"youtu.be", "www.youtu.be"}:
        parts = [part for part in parsed.path.split("/") if part]
        candidate = parts[0] if len(parts) == 1 else None
    elif host in _HOSTS:
        parts = [part for part in parsed.path.split("/") if part]
        if parsed.path.rstrip("/") == "/watch":
            candidate = parse_qs(parsed.query).get("v", [None])[0]
        elif len(parts) == 2 and parts[0] in {"shorts", "live", "embed"}:
            candidate = parts[1]
    if candidate and _VIDEO_ID.fullmatch(candidate):
        return candidate
    raise ConnectorExecutionError("invalid_input", "Invalid or unsupported YouTube video ID/URL.")


def parse_channel_ref(value: str) -> tuple[str, str]:
    if not isinstance(value, str):
        raise ConnectorExecutionError("invalid_input", "Invalid YouTube channel reference.")
    value = unquote(value.strip())
    if _CHANNEL_ID.fullmatch(value):
        return "id", value
    if _HANDLE.fullmatch(value):
        return "forHandle", value.removeprefix("@")
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
        raise ConnectorExecutionError("invalid_input", "Invalid YouTube channel URL.")
    if (parsed.hostname or "").lower() not in _HOSTS:
        raise ConnectorExecutionError("invalid_input", "Invalid YouTube channel reference.")
    parts = [part for part in parsed.path.split("/") if part]
    if not parts:
        raise ConnectorExecutionError("invalid_input", "Invalid YouTube channel URL.")
    if len(parts) == 1 and _CHANNEL_ID.fullmatch(parts[0]):
        return "id", parts[0]
    if parts[0] == "channel" and len(parts) == 2 and _CHANNEL_ID.fullmatch(parts[1]):
        return "id", parts[1]
    if parts[0] == "user" and len(parts) == 2 and parts[1]:
        return "forUsername", parts[1]
    if len(parts) == 1 and parts[0].startswith("@") and _HANDLE.fullmatch(parts[0]):
        return "forHandle", parts[0][1:]
    if parts[0] == "c":
        raise ConnectorExecutionError(
            "invalid_input",
            "Custom channel URLs are ambiguous; use youtube_search_channels to resolve one.",
        )
    raise ConnectorExecutionError("invalid_input", "Invalid or unsupported YouTube channel URL.")
