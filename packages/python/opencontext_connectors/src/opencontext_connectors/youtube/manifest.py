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


def _search_properties(video: bool) -> dict[str, dict[str, Any]]:
    props: dict[str, dict[str, Any]] = {
        "query": {"type": "string", "minLength": 1},
        "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
        "cursor": {"type": ["string", "null"]},
        "order": {
            "type": "string",
            "enum": ["relevance", "date", "rating", "title", "viewCount"],
            "default": "relevance",
        },
        "region_code": {"type": ["string", "null"], "pattern": "^[A-Za-z]{2}$"},
        "relevance_language": {"type": ["string", "null"]},
        "safe_search": {
            "type": "string",
            "enum": ["none", "moderate", "strict"],
            "default": "moderate",
        },
    }
    if video:
        props.update(
            {
                "channel_id": {"type": ["string", "null"]},
                "published_after": {"type": ["string", "null"], "format": "date-time"},
                "published_before": {"type": ["string", "null"], "format": "date-time"},
                "duration": {
                    "type": "string",
                    "enum": ["any", "short", "medium", "long"],
                    "default": "any",
                },
                "caption": {
                    "type": "string",
                    "enum": ["any", "closedCaption", "none"],
                    "default": "any",
                },
                "event_type": {
                    "type": "string",
                    "enum": ["any", "completed", "live", "upcoming"],
                    "default": "any",
                },
            }
        )
    return props


def manifest(access_mode: str = "official_public") -> ConnectorManifest:
    tools = [
        ConnectorTool(
            name="youtube_search_videos",
            description="Search public videos and return enriched metadata and native counters.",
            parameters=[
                ConnectorToolParameter("query", "string", True, "Search query."),
                ConnectorToolParameter("limit", "integer", False, "Maximum result count."),
            ],
            input_schema=_schema(_search_properties(True), ["query"]),
        ),
        ConnectorTool(
            name="youtube_search_channels",
            description="Search public channels and return enriched channel metadata.",
            input_schema=_schema(_search_properties(False), ["query"]),
        ),
        ConnectorTool(
            name="youtube_get_video",
            description="Fetch one video by ID or supported YouTube URL.",
            parameters=[ConnectorToolParameter("video_ref", "string", True, "Video ID or URL.")],
            input_schema=_schema({"video_ref": {"type": "string", "minLength": 1}}, ["video_ref"]),
        ),
        ConnectorTool(
            name="youtube_get_videos",
            description="Fetch up to 50 unique videos while preserving request order.",
            input_schema=_schema(
                {
                    "video_refs": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 1,
                        "maxItems": 50,
                    }
                },
                ["video_refs"],
            ),
        ),
        ConnectorTool(
            name="youtube_get_channel",
            description="Resolve and fetch a channel by ID, handle, or supported canonical URL.",
            parameters=[
                ConnectorToolParameter("channel_ref", "string", True, "Channel ID, handle, or URL.")
            ],
            input_schema=_schema(
                {
                    "channel_ref": {"type": "string", "minLength": 1},
                    "hl": {"type": ["string", "null"]},
                },
                ["channel_ref"],
            ),
        ),
        ConnectorTool(
            name="youtube_list_channel_videos",
            description="Page through a channel uploads playlist, optionally enriching video details.",
            input_schema=_schema(
                {
                    "channel_ref": {"type": "string", "minLength": 1},
                    "cursor": {"type": ["string", "null"]},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
                    "include_details": {"type": "boolean", "default": True},
                },
                anyOf=[{"required": ["channel_ref"]}, {"required": ["cursor"]}],
            ),
        ),
        ConnectorTool(
            name="youtube_get_comments",
            description="Fetch public comment threads with YouTube-embedded replies.",
            input_schema=_schema(
                {
                    "video_id": {"type": "string", "minLength": 1},
                    "channel_id": {"type": "string", "minLength": 1},
                    "cursor": {"type": ["string", "null"]},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
                    "order": {"type": "string", "enum": ["time", "relevance"], "default": "relevance"},
                    "search_terms": {"type": ["string", "null"]},
                },
                oneOf=[{"required": ["video_id"]}, {"required": ["channel_id"]}],
            ),
        ),
        ConnectorTool(
            name="youtube_get_comment_replies",
            description="Fetch direct replies for one top-level comment.",
            input_schema=_schema(
                {
                    "parent_comment_id": {"type": "string", "minLength": 1},
                    "cursor": {"type": ["string", "null"]},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
                },
                ["parent_comment_id"],
            ),
        ),
    ]
    # Transcript support is deliberately absent until an authorized adapter is configured.
    return ConnectorManifest(
        id="youtube",
        name="YouTube",
        category="videos_channels",
        description="Search videos and read channel, engagement, view, and subscriber metadata.",
        compliance_notes=(
            "Uses the official YouTube Data API. Public mode does not expose transcripts; "
            "caption text requires owner authorization or licensed data."
        ),
        tools=tools,
    )
