from typing import Any

from opencontext_connector_sdk import ConnectorManifest, ConnectorTool, ConnectorToolParameter


def _schema(
    properties: dict[str, dict[str, Any]], required: list[str] | None = None
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": False,
    }


def _page(default: int = 25) -> dict[str, dict[str, Any]]:
    return {
        "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": default},
        "cursor": {"type": ["string", "null"]},
        "include_over_18": {"type": "boolean", "default": False},
    }


def _listing_ref(name: str) -> dict[str, dict[str, Any]]:
    return {
        name: {"type": "string", "minLength": 1},
        "sort": {
            "type": "string",
            "enum": ["hot", "new", "top", "controversial"],
            "default": "new",
        },
        "time": {
            "type": ["string", "null"],
            "enum": ["hour", "day", "week", "month", "year", "all", None],
        },
        **_page(),
    }


def manifest(
    access_mode: str = "official_public", *, enable_user_history: bool = False
) -> ConnectorManifest:
    tools = [
        ConnectorTool(
            name="reddit_search_posts",
            description="Search public Reddit posts globally or within one subreddit.",
            parameters=[
                ConnectorToolParameter("query", "string", True, "Reddit post search query."),
                ConnectorToolParameter(
                    "subreddit", "string", False, "Optional subreddit name or URL."
                ),
                ConnectorToolParameter("limit", "integer", False, "Maximum result count."),
            ],
            input_schema=_schema(
                {
                    "query": {"type": "string", "minLength": 1, "maxLength": 512},
                    "subreddit": {"type": ["string", "null"]},
                    "sort": {
                        "type": "string",
                        "enum": ["relevance", "hot", "top", "new", "comments"],
                        "default": "relevance",
                    },
                    "time": {
                        "type": "string",
                        "enum": ["hour", "day", "week", "month", "year", "all"],
                        "default": "all",
                    },
                    **_page(),
                },
                ["query"],
            ),
        ),
        ConnectorTool(
            name="reddit_get_post",
            description="Fetch one public Reddit post by ID, fullname, or supported URL.",
            parameters=[ConnectorToolParameter("post_ref", "string", True, "Post reference.")],
            input_schema=_schema(
                {
                    "post_ref": {"type": "string", "minLength": 1},
                    "include_over_18": {"type": "boolean", "default": False},
                },
                ["post_ref"],
            ),
        ),
        ConnectorTool(
            name="reddit_get_posts",
            description="Fetch up to 100 public Reddit posts while preserving request order.",
            input_schema=_schema(
                {
                    "post_refs": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 1,
                        "maxItems": 100,
                    },
                    "include_over_18": {"type": "boolean", "default": False},
                },
                ["post_refs"],
            ),
        ),
        ConnectorTool(
            name="reddit_get_comment",
            description="Fetch one public Reddit comment by ID, fullname, or supported URL.",
            input_schema=_schema(
                {"comment_ref": {"type": "string", "minLength": 1}}, ["comment_ref"]
            ),
        ),
        ConnectorTool(
            name="reddit_get_post_comments",
            description="Fetch one available page of a Reddit post's public comment tree.",
            input_schema=_schema(
                {
                    "post_ref": {"type": "string", "minLength": 1},
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 100,
                        "default": 100,
                    },
                    "sort": {
                        "type": "string",
                        "enum": [
                            "confidence",
                            "top",
                            "new",
                            "controversial",
                            "old",
                            "qa",
                            "live",
                        ],
                        "default": "confidence",
                    },
                    "depth": {"type": ["integer", "null"], "minimum": 1, "maximum": 100},
                    "focus_comment": {"type": ["string", "null"]},
                    "context": {"type": "integer", "minimum": 0, "maximum": 8, "default": 0},
                    "include_over_18": {"type": "boolean", "default": False},
                },
                ["post_ref"],
            ),
        ),
        ConnectorTool(
            name="reddit_get_more_comments",
            description="Expand one provider-issued Reddit comment-tree continuation.",
            input_schema=_schema({"cursor": {"type": "string", "minLength": 1}}, ["cursor"]),
        ),
        ConnectorTool(
            name="reddit_search_communities",
            description="Search public Reddit communities by title and description.",
            input_schema=_schema(
                {
                    "query": {"type": "string", "minLength": 1, "maxLength": 512},
                    "sort": {
                        "type": "string",
                        "enum": ["relevance", "activity"],
                        "default": "relevance",
                    },
                    **_page(),
                },
                ["query"],
            ),
        ),
        ConnectorTool(
            name="reddit_get_community",
            description="Fetch public Reddit community metadata by name or supported URL.",
            input_schema=_schema({"subreddit": {"type": "string", "minLength": 1}}, ["subreddit"]),
        ),
        ConnectorTool(
            name="reddit_list_community_posts",
            description="Fetch one public page of posts from a Reddit community.",
            input_schema=_schema(
                {
                    "subreddit": {"type": "string", "minLength": 1},
                    "sort": {
                        "type": "string",
                        "enum": ["hot", "new", "top", "controversial", "rising"],
                        "default": "hot",
                    },
                    "time": {
                        "type": "string",
                        "enum": ["hour", "day", "week", "month", "year", "all"],
                        "default": "all",
                    },
                    **_page(),
                },
                ["subreddit"],
            ),
        ),
        ConnectorTool(
            name="reddit_get_user",
            description="Fetch one public Reddit user profile by username or supported URL.",
            input_schema=_schema({"user_ref": {"type": "string", "minLength": 1}}, ["user_ref"]),
        ),
    ]
    if enable_user_history:
        tools.extend(
            [
                ConnectorTool(
                    name="reddit_list_user_posts",
                    description="Fetch one available page of a Reddit user's public posts.",
                    input_schema=_schema(_listing_ref("user_ref"), ["user_ref"]),
                    required_capability="public_user_history",
                ),
                ConnectorTool(
                    name="reddit_list_user_comments",
                    description="Fetch one available page of a Reddit user's public comments.",
                    input_schema=_schema(_listing_ref("user_ref"), ["user_ref"]),
                    required_capability="public_user_history",
                ),
            ]
        )
    return ConnectorManifest(
        id="reddit",
        name="Reddit",
        category="posts_comments_communities",
        description="Search and retrieve approved public Reddit posts, comments, communities, and users.",
        compliance_notes=(
            "Uses Reddit's official OAuth Data API only. Deployment requires approved API "
            "access and must honor rate limits, attribution, retention, and deletion rules."
        ),
        tools=tools,
    )
