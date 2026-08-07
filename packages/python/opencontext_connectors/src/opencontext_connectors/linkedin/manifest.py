from typing import Any

from opencontext_connector_sdk import ConnectorManifest, ConnectorTool


def _schema(
    properties: dict[str, dict[str, Any]], required: list[str] | None = None
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": False,
    }


def manifest(
    access_mode: str = "official_identity", *, enable_community_management: bool = False
) -> ConnectorManifest:
    tools = [
        ConnectorTool(
            name="linkedin_get_me",
            description="Retrieve the authenticated member's permitted OpenID Connect identity.",
            required_capability="authenticated_identity",
            input_schema=_schema({}),
        )
    ]
    if enable_community_management:
        tools.extend(
            [
                ConnectorTool(
                    name="linkedin_list_administered_organizations",
                    description=(
                        "List one page of organizations the authenticated member is approved "
                        "to administer."
                    ),
                    required_capability="authorized_organizations",
                    input_schema=_schema(
                        {
                            "limit": {
                                "type": "integer",
                                "minimum": 1,
                                "maximum": 100,
                                "default": 10,
                            },
                            "cursor": {"type": ["string", "null"]},
                        }
                    ),
                ),
                ConnectorTool(
                    name="linkedin_get_organization",
                    description="Retrieve one allowlisted organization after a current role check.",
                    required_capability="authorized_organizations",
                    input_schema=_schema(
                        {"organization_ref": {"type": "string", "minLength": 1}},
                        ["organization_ref"],
                    ),
                ),
            ]
        )
    return ConnectorManifest(
        id="linkedin",
        name="LinkedIn Official",
        category="authorized_identity_organization_management",
        description="Read authorized identity and organization data through official LinkedIn APIs.",
        compliance_notes=(
            "Official LinkedIn data is restricted to approved identity or page-management "
            "purposes. It is not public profile search or sales enrichment and must not be "
            "combined with professional-provider data."
        ),
        tools=tools,
    )
