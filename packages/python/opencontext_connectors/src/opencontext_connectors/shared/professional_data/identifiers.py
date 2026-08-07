import re
from urllib.parse import urlparse

from opencontext_connector_sdk import ConnectorExecutionError

_PROVIDER_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,511}$")
_DOMAIN = re.compile(
    r"^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$"
)
_LINKEDIN_HOSTS = {"linkedin.com", "www.linkedin.com"}


def parse_person_ref(ref: str) -> str:
    value = _required(ref, "person")
    if _PROVIDER_ID.fullmatch(value):
        return value
    parsed = _https_url(value, "person")
    parts = [part for part in parsed.path.split("/") if part]
    if parsed.hostname in _LINKEDIN_HOSTS and len(parts) == 2 and parts[0] == "in":
        return parsed.geturl()
    raise ConnectorExecutionError("invalid_input", "Unsupported professional person reference.")


def parse_company_ref(ref: str) -> str:
    value = _required(ref, "company")
    domain = value.lower().removeprefix("www.")
    if _DOMAIN.fullmatch(domain):
        return domain
    if _PROVIDER_ID.fullmatch(value):
        return value
    parsed = _https_url(value, "company")
    parts = [part for part in parsed.path.split("/") if part]
    if parsed.hostname in _LINKEDIN_HOSTS and len(parts) == 2 and parts[0] == "company":
        return parsed.geturl()
    raise ConnectorExecutionError("invalid_input", "Unsupported professional company reference.")


def normalize_domain(value: str) -> str:
    domain = _required(value, "domain").lower().removeprefix("www.")
    if not _DOMAIN.fullmatch(domain):
        raise ConnectorExecutionError("invalid_input", "Invalid company domain.")
    return domain


def _required(value: str, kind: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 2048:
        raise ConnectorExecutionError("invalid_input", f"A valid {kind} reference is required.")
    return value.strip()


def _https_url(value: str, kind: str):  # return type omitted for Python 3.10 compatibility
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ConnectorExecutionError("invalid_input", f"Unsupported professional {kind} URL.")
    if parsed.query or parsed.fragment:
        parsed = parsed._replace(query="", fragment="")
    return parsed
