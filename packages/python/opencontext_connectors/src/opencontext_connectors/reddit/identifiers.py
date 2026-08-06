import re
from urllib.parse import unquote, urlparse

from opencontext_connector_sdk import ConnectorExecutionError

_ID36 = re.compile(r"^[a-z0-9]{1,13}$", re.IGNORECASE)
_POST_FULLNAME = re.compile(r"^t3_([a-z0-9]{1,13})$", re.IGNORECASE)
_COMMENT_FULLNAME = re.compile(r"^t1_([a-z0-9]{1,13})$", re.IGNORECASE)
_SUBREDDIT = re.compile(r"^[A-Za-z0-9_]{2,21}$")
_USERNAME = re.compile(r"^[A-Za-z0-9_-]{3,20}$")
_HOSTS = {"reddit.com", "www.reddit.com", "old.reddit.com"}
_SHORT_HOSTS = {"redd.it", "www.redd.it"}


def parse_post_id(value: str) -> str:
    ref = _required(value, "post")
    match = _POST_FULLNAME.fullmatch(ref)
    if match:
        return match.group(1).lower()
    if _ID36.fullmatch(ref):
        return ref.lower()
    parsed = _url(ref, "post")
    host = (parsed.hostname or "").lower()
    parts = _parts(parsed.path)
    if host in _SHORT_HOSTS and len(parts) == 1 and _ID36.fullmatch(parts[0]):
        return parts[0].lower()
    if host in _HOSTS and "comments" in parts:
        index = parts.index("comments")
        if index + 1 < len(parts) and _ID36.fullmatch(parts[index + 1]):
            return parts[index + 1].lower()
    raise ConnectorExecutionError("invalid_input", "Invalid or unsupported Reddit post reference.")


def parse_comment_id(value: str) -> str:
    ref = _required(value, "comment")
    match = _COMMENT_FULLNAME.fullmatch(ref)
    if match:
        return match.group(1).lower()
    if _ID36.fullmatch(ref):
        return ref.lower()
    parsed = _url(ref, "comment")
    parts = _parts(parsed.path)
    if (parsed.hostname or "").lower() in _HOSTS and "comments" in parts:
        index = parts.index("comments")
        tail = parts[index + 2 :]
        if tail and _ID36.fullmatch(tail[-1]):
            return tail[-1].lower()
    raise ConnectorExecutionError(
        "invalid_input", "Invalid or unsupported Reddit comment reference."
    )


def parse_subreddit(value: str) -> str:
    ref = unquote(_required(value, "subreddit")).strip("/")
    if ref.lower().startswith("r/"):
        ref = ref[2:]
    if _SUBREDDIT.fullmatch(ref):
        return ref
    parsed = _url(ref, "subreddit")
    parts = _parts(parsed.path)
    if (
        (parsed.hostname or "").lower() in _HOSTS
        and len(parts) >= 2
        and parts[0].lower() == "r"
        and _SUBREDDIT.fullmatch(parts[1])
    ):
        return parts[1]
    raise ConnectorExecutionError("invalid_input", "Invalid Reddit subreddit reference.")


def parse_username(value: str) -> str:
    ref = unquote(_required(value, "user")).strip("/")
    lowered = ref.lower()
    if lowered.startswith("u/"):
        ref = ref[2:]
    elif lowered.startswith("user/"):
        ref = ref[5:]
    if _USERNAME.fullmatch(ref):
        return ref
    parsed = _url(ref, "user")
    parts = _parts(parsed.path)
    if (
        (parsed.hostname or "").lower() in _HOSTS
        and len(parts) >= 2
        and parts[0].lower() in {"u", "user"}
        and _USERNAME.fullmatch(parts[1])
    ):
        return parts[1]
    raise ConnectorExecutionError("invalid_input", "Invalid Reddit user reference.")


def post_fullname(value: str) -> str:
    return f"t3_{parse_post_id(value)}"


def comment_fullname(value: str) -> str:
    return f"t1_{parse_comment_id(value)}"


def _required(value: str, kind: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError("invalid_input", f"Reddit {kind} reference is required.")
    return value.strip()


def _url(value: str, kind: str):
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
        raise ConnectorExecutionError("invalid_input", f"Invalid Reddit {kind} URL.")
    return parsed


def _parts(path: str) -> list[str]:
    return [part for part in unquote(path).split("/") if part]
