from opencontext_connector_sdk import ConnectorManifest, ConnectorTool, ConnectorToolParameter


def manifest() -> ConnectorManifest:
    return ConnectorManifest(
        id="x",
        name="X",
        category="posts_profiles_conversations",
        description="Search public posts, profiles, lists, and conversations across X.",
        compliance_notes="Use the official X API. Do not scrape or bypass platform access controls.",
        tools=[
            ConnectorTool(
                name="x_search_posts",
                description="Search public posts.",
                parameters=[
                    ConnectorToolParameter("query", "string", True, "Search query."),
                    ConnectorToolParameter("limit", "integer", False, "Maximum result count."),
                ],
            ),
            ConnectorTool(
                name="x_get_profile",
                description="Fetch public profile metadata.",
                parameters=[ConnectorToolParameter("username", "string", True, "X username.")],
            ),
            ConnectorTool(
                name="x_get_conversation",
                description="Fetch a public conversation thread where permitted by the API.",
                parameters=[ConnectorToolParameter("post_id", "string", True, "Root post id.")],
            ),
        ],
    )
