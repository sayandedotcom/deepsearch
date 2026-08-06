from typing import Any

from opencontext_connector_sdk import ConnectorManifest, ConnectorTool, ConnectorToolParameter


def _schema(
    properties: dict[str, dict[str, Any]], required: list[str] | None = None, **extra: Any
) -> dict[str, Any]:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": False,
    }
    schema.update(extra)
    return schema


def _common_page_props(default: int, maximum: int) -> dict[str, dict[str, Any]]:
    return {
        "limit": {"type": "integer", "minimum": 1, "maximum": maximum, "default": default},
        "cursor": {"type": ["string", "null"]},
        "include_provider_data": {"type": "boolean", "default": False},
        "max_cost_usd": {"type": ["string", "null"], "pattern": r"^\d+(\.\d{1,6})?$"},
    }


def _post_options() -> dict[str, dict[str, Any]]:
    return {
        "post_fields": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
        "expansions": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
        "user_fields": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
        "media_fields": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
    }


def _search_props() -> dict[str, dict[str, Any]]:
    props = {
        "query": {"type": "string", "minLength": 1, "maxLength": 4096},
        "start_time": {"type": ["string", "null"], "format": "date-time"},
        "end_time": {"type": ["string", "null"], "format": "date-time"},
        "since_id": {"type": ["string", "null"], "pattern": r"^[0-9]{1,19}$"},
        "until_id": {"type": ["string", "null"], "pattern": r"^[0-9]{1,19}$"},
        "sort_order": {
            "type": "string",
            "enum": ["recency", "relevancy"],
            "default": "recency",
        },
    }
    props.update(_common_page_props(25, 100))
    props.update(_post_options())
    return props


def _timeline_props() -> dict[str, dict[str, Any]]:
    props = {
        "user_ref": {"type": "string", "minLength": 1},
        "start_time": {"type": ["string", "null"], "format": "date-time"},
        "end_time": {"type": ["string", "null"], "format": "date-time"},
        "since_id": {"type": ["string", "null"], "pattern": r"^[0-9]{1,19}$"},
        "until_id": {"type": ["string", "null"], "pattern": r"^[0-9]{1,19}$"},
        "exclude": {
            "type": "array",
            "items": {"type": "string", "enum": ["replies", "reposts"]},
            "uniqueItems": True,
        },
    }
    props.update(_common_page_props(25, 100))
    props.update(_post_options())
    return props


def _list_post_props() -> dict[str, dict[str, Any]]:
    props = {"list_ref": {"type": "string", "minLength": 1}}
    props.update(_common_page_props(25, 100))
    props.update(_post_options())
    return props


def manifest(access_mode: str = "official_public") -> ConnectorManifest:
    tools = [
        ConnectorTool(
            name="x_search_recent_posts",
            description="Search recent public X Posts from the official seven-day search index.",
            parameters=[
                ConnectorToolParameter("query", "string", True, "X search query."),
                ConnectorToolParameter("limit", "integer", False, "Maximum result count."),
            ],
            input_schema=_schema(_search_props(), ["query"]),
        ),
        ConnectorTool(
            name="x_get_post",
            description="Fetch one public Post by ID or supported X/Twitter URL.",
            parameters=[ConnectorToolParameter("post_ref", "string", True, "Post ID or URL.")],
            input_schema=_schema(
                {
                    "post_ref": {"type": "string", "minLength": 1},
                    "include_provider_data": {"type": "boolean", "default": False},
                    "max_cost_usd": {"type": ["string", "null"], "pattern": r"^\d+(\.\d{1,6})?$"},
                    **_post_options(),
                },
                ["post_ref"],
            ),
        ),
        ConnectorTool(
            name="x_get_posts",
            description="Fetch up to 100 public Posts while preserving request order.",
            input_schema=_schema(
                {
                    "post_refs": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 1,
                        "maxItems": 100,
                    },
                    "include_provider_data": {"type": "boolean", "default": False},
                    "max_cost_usd": {"type": ["string", "null"], "pattern": r"^\d+(\.\d{1,6})?$"},
                    **_post_options(),
                },
                ["post_refs"],
            ),
        ),
        ConnectorTool(
            name="x_get_conversation",
            description="Fetch one page of a public conversation using conversation_id search.",
            input_schema=_schema(
                {
                    "post_ref": {"type": "string", "minLength": 1},
                    "scope": {"type": "string", "enum": ["recent", "all"], "default": "recent"},
                    **_common_page_props(25, 100),
                    **_post_options(),
                },
                ["post_ref"],
            ),
        ),
        ConnectorTool(
            name="x_get_user",
            description="Resolve and fetch one public X user by ID, username, or profile URL.",
            parameters=[
                ConnectorToolParameter("user_ref", "string", True, "User ID, username, or URL.")
            ],
            input_schema=_schema(
                {
                    "user_ref": {"type": "string", "minLength": 1},
                    "include_provider_data": {"type": "boolean", "default": False},
                    "max_cost_usd": {"type": ["string", "null"], "pattern": r"^\d+(\.\d{1,6})?$"},
                },
                ["user_ref"],
            ),
        ),
        ConnectorTool(
            name="x_get_user_posts",
            description="Fetch one public page from a user's Post timeline.",
            input_schema=_schema(_timeline_props(), ["user_ref"]),
        ),
        ConnectorTool(
            name="x_get_user_mentions",
            description="Fetch one public page from a user's mention timeline.",
            input_schema=_schema(_timeline_props(), ["user_ref"]),
        ),
        ConnectorTool(
            name="x_get_list",
            description="Fetch public X List metadata by List ID or supported URL.",
            input_schema=_schema(
                {
                    "list_ref": {"type": "string", "minLength": 1},
                    "include_provider_data": {"type": "boolean", "default": False},
                    "max_cost_usd": {"type": ["string", "null"], "pattern": r"^\d+(\.\d{1,6})?$"},
                },
                ["list_ref"],
            ),
        ),
        ConnectorTool(
            name="x_get_list_posts",
            description="Fetch one public page of Posts from an X List.",
            input_schema=_schema(_list_post_props(), ["list_ref"]),
        ),
        ConnectorTool(
            name="x_get_list_members",
            description="Fetch one public page of members from an X List.",
            input_schema=_schema(
                {
                    "list_ref": {"type": "string", "minLength": 1},
                    **_common_page_props(10, 100),
                },
                ["list_ref"],
            ),
        ),
    ]
    if access_mode == "official_full_archive":
        tools.insert(
            1,
            ConnectorTool(
                name="x_search_all_posts",
                description="Search the full public X Post archive when the project is entitled.",
                input_schema=_schema(_search_props(), ["query"]),
                required_capability="full_archive_search",
            ),
        )
    return ConnectorManifest(
        id="x",
        name="X",
        category="posts_profiles_conversations",
        description="Search public posts, profiles, lists, and conversations across X.",
        compliance_notes=(
            "Uses the official X API v2. Public mode is read-only, cost-gated, and does "
            "not scrape pages or bypass platform access controls."
        ),
        tools=tools,
    )
