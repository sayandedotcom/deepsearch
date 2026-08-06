import re
from urllib.parse import urlparse

from opencontext_connector_sdk import ConnectorExecutionError

_ID = re.compile(r"^[0-9]{1,19}$")
_USERNAME = re.compile(r"^[A-Za-z0-9_]{1,15}$")
_HOSTS = {"x.com", "www.x.com", "mobile.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"}


def parse_post_id(ref: str) -> str:
    value = ref.strip()
    if _ID.fullmatch(value):
        return value
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.netloc.lower() not in _HOSTS:
        raise ConnectorExecutionError("invalid_input", "Unsupported X Post reference.")
    parts = [part for part in parsed.path.split("/") if part]
    for marker in ("status", "statuses"):
        if marker in parts:
            index = parts.index(marker)
            if index + 1 < len(parts) and _ID.fullmatch(parts[index + 1]):
                return parts[index + 1]
    raise ConnectorExecutionError("invalid_input", "X Post reference must include a numeric Post ID.")


def parse_user_ref(ref: str) -> tuple[str, str]:
    value = ref.strip()
    if _ID.fullmatch(value):
        return "id", value
    value = value.removeprefix("@")
    if _USERNAME.fullmatch(value):
        return "username", value
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.netloc.lower() not in _HOSTS:
        raise ConnectorExecutionError("invalid_input", "Unsupported X user reference.")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) == 1 and _USERNAME.fullmatch(parts[0]):
        return "username", parts[0]
    raise ConnectorExecutionError("invalid_input", "X user reference must be an ID or username.")


def parse_list_id(ref: str) -> str:
    value = ref.strip()
    if _ID.fullmatch(value):
        return value
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.netloc.lower() not in _HOSTS:
        raise ConnectorExecutionError("invalid_input", "Unsupported X List reference.")
    parts = [part for part in parsed.path.split("/") if part]
    if "lists" in parts:
        index = parts.index("lists")
        if index + 1 < len(parts) and _ID.fullmatch(parts[index + 1]):
            return parts[index + 1]
    raise ConnectorExecutionError("invalid_input", "X List reference must include a numeric List ID.")
