from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError

from opencontext_connectors.linkedin.identifiers import organization_id_from_urn, organization_urn


def normalize_identity(payload: dict[str, Any]) -> dict[str, Any]:
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "LinkedIn userinfo is missing its subject."
        )
    return {
        "subject": subject,
        "name": _string(payload.get("name")),
        "given_name": _string(payload.get("given_name")),
        "family_name": _string(payload.get("family_name")),
        "picture": _https_url(payload.get("picture")),
        "locale": _string(payload.get("locale")),
        "email": _string(payload.get("email")),
        "email_verified": (
            payload.get("email_verified")
            if isinstance(payload.get("email_verified"), bool)
            else None
        ),
    }


def normalize_authorization(payload: dict[str, Any]) -> dict[str, Any] | None:
    organization_id = organization_id_from_urn(payload.get("organizationTarget"))
    if not organization_id:
        return None
    state = payload.get("state")
    if state != "APPROVED":
        return None
    return {
        "organization_id": organization_id,
        "organization_urn": organization_urn(organization_id),
        "role": _string(payload.get("role")),
        "state": state,
        "role_assignee": _string(payload.get("roleAssignee")),
    }


def normalize_organization(payload: dict[str, Any], organization_id: str) -> dict[str, Any]:
    payload_id = payload.get("id")
    if payload_id is not None and str(payload_id) != organization_id:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "LinkedIn returned a different organization."
        )
    return {
        "id": organization_id,
        "urn": organization_urn(organization_id),
        "name": _localized(payload.get("name")),
        "localized_name": _string(payload.get("localizedName")),
        "vanity_name": _string(payload.get("vanityName")),
        "website": _string(payload.get("localizedWebsite")),
        "description": _localized(payload.get("description")),
        "organization_type": _string(payload.get("primaryOrganizationType")),
        "industries": _string_list(payload.get("industries")),
        "locations": _dict_list(payload.get("locations")),
        "logo": payload.get("logoV2") if isinstance(payload.get("logoV2"), dict) else {},
    }


def _localized(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return None
    localized = value.get("localized")
    if not isinstance(localized, dict):
        return None
    return next((item for item in localized.values() if isinstance(item, str)), None)


def _dict_list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)][:100]


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)][:100]


def _https_url(value: Any) -> str | None:
    return value if isinstance(value, str) and value.startswith("https://") else None


def _string(value: Any) -> str | None:
    return value if isinstance(value, str) else None
