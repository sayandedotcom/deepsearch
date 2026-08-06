from opencontext_connector_sdk import ConnectorManifest, ConnectorTool, ConnectorToolParameter


def manifest() -> ConnectorManifest:
    return ConnectorManifest(
        id="reddit",
        name="Reddit",
        category="posts_comments_communities",
        description="Search public posts, comments, communities, and users across Reddit.",
        compliance_notes=(
            "Use Reddit's official API and honor commercial access, rate limits, "
            "and deletion requirements."
        ),
        tools=[
            ConnectorTool(
                name="reddit_search_posts",
                description="Search public Reddit posts.",
                parameters=[
                    ConnectorToolParameter("query", "string", True, "Search query."),
                    ConnectorToolParameter("subreddit", "string", False, "Optional subreddit filter."),
                    ConnectorToolParameter("limit", "integer", False, "Maximum result count."),
                ],
            ),
            ConnectorTool(
                name="reddit_search_comments",
                description="Search public Reddit comments when permitted by the upstream API plan.",
                parameters=[ConnectorToolParameter("query", "string", True, "Search query.")],
            ),
            ConnectorTool(
                name="reddit_get_community",
                description="Fetch subreddit metadata.",
                parameters=[ConnectorToolParameter("subreddit", "string", True, "Subreddit name.")],
            ),
        ],
    )
