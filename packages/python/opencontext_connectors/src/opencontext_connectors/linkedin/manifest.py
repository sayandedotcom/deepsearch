from opencontext_connector_sdk import ConnectorManifest, ConnectorTool, ConnectorToolParameter


def manifest() -> ConnectorManifest:
    return ConnectorManifest(
        id="linkedin",
        name="LinkedIn",
        category="professional_profiles_companies",
        description="Read owned organization data and licensed professional/company data.",
        compliance_notes=(
            "Use LinkedIn official APIs for authorized organization/member data. "
            "For broad people/company search, use a licensed professional data provider."
        ),
        tools=[
            ConnectorTool(
                name="linkedin_get_organization",
                description="Fetch authorized organization metadata.",
                parameters=[
                    ConnectorToolParameter(
                        "organization_id",
                        "string",
                        True,
                        "LinkedIn organization id.",
                    )
                ],
            ),
            ConnectorTool(
                name="linkedin_search_professional_profiles",
                description="Search licensed professional profile data through an approved provider.",
                parameters=[ConnectorToolParameter("query", "string", True, "Search query.")],
            ),
            ConnectorTool(
                name="linkedin_search_companies",
                description="Search licensed company data through an approved provider.",
                parameters=[ConnectorToolParameter("query", "string", True, "Search query.")],
            ),
        ],
    )
