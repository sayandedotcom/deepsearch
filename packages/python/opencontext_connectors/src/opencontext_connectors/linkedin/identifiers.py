import re

from opencontext_connector_sdk import ConnectorExecutionError

_ORGANIZATION_ID = re.compile(r"^[0-9]{1,19}$")
_ORGANIZATION_URN = re.compile(r"^urn:li:organization:([0-9]{1,19})$")


def parse_organization_id(ref: str) -> str:
    if not isinstance(ref, str):
        raise ConnectorExecutionError("invalid_input", "Organization reference is required.")
    value = ref.strip()
    if _ORGANIZATION_ID.fullmatch(value):
        return value
    match = _ORGANIZATION_URN.fullmatch(value)
    if match:
        return match.group(1)
    raise ConnectorExecutionError(
        "invalid_input",
        "LinkedIn organization reference must be a numeric ID or organization URN.",
    )


def organization_id_from_urn(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    match = _ORGANIZATION_URN.fullmatch(value)
    return match.group(1) if match else None


def organization_urn(organization_id: str) -> str:
    return f"urn:li:organization:{organization_id}"
