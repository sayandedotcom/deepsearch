from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

from opencontext_connector_sdk import (
    Connector,
    ConnectorExecutionError,
    ConnectorProvenance,
    ConnectorResult,
    ConnectorWarning,
    ToolContext,
)

from opencontext_connectors.youtube.client import YouTubeClient
from opencontext_connectors.youtube.config import YouTubeConfig
from opencontext_connectors.youtube.cursors import decode_cursor, encode_cursor
from opencontext_connectors.youtube.identifiers import parse_channel_ref, parse_video_id
from opencontext_connectors.youtube.manifest import manifest
from opencontext_connectors.youtube.normalizers import (
    normalize_channel,
    normalize_comment,
    normalize_thread,
    normalize_video,
)
from opencontext_connectors.youtube.quota import usage_for

VIDEO_PARTS = "snippet,contentDetails,statistics,status,liveStreamingDetails,topicDetails"
CHANNEL_PARTS = "snippet,contentDetails,statistics,status,brandingSettings,topicDetails"


class YouTubeConnector(Connector):
    def __init__(
        self,
        config: YouTubeConfig | None = None,
        client: YouTubeClient | None = None,
    ) -> None:
        self.config = config or YouTubeConfig.from_env()
        self.client = client or YouTubeClient(self.config)

    def manifest(self):  # type intentionally inferred for compatibility with the SDK
        return manifest(self.config.access_mode)

    async def close(self) -> None:
        await self.client.close()

    async def execute(
        self, tool: str, arguments: dict[str, Any], context: ToolContext | None = None
    ) -> ConnectorResult:
        handlers: dict[str, Callable[[dict[str, Any]], Awaitable[ConnectorResult]]] = {
            "youtube_search_videos": self._search_videos,
            "youtube_search_channels": self._search_channels,
            "youtube_get_video": self._get_video,
            "youtube_get_videos": self._get_videos,
            "youtube_get_channel": self._get_channel,
            "youtube_list_channel_videos": self._list_channel_videos,
            "youtube_get_comments": self._get_comments,
            "youtube_get_comment_replies": self._get_comment_replies,
        }
        handler = handlers.get(tool)
        if handler is None:
            raise ConnectorExecutionError("invalid_input", f"Unknown YouTube tool: {tool}.")
        if not isinstance(arguments, dict):
            raise ConnectorExecutionError("invalid_input", "Tool arguments must be an object.")
        return await handler(arguments)

    def _result(
        self,
        tool: str,
        items: list[dict[str, Any]],
        operations: tuple[str, ...],
        *,
        next_cursor: str | None = None,
        missing_ids: list[str] | None = None,
        warnings: list[ConnectorWarning] | None = None,
    ) -> ConnectorResult:
        return ConnectorResult(
            connector="youtube",
            tool=tool,
            items=items,
            next_cursor=next_cursor,
            has_more=next_cursor is not None,
            missing_ids=missing_ids or [],
            warnings=warnings or [],
            provenance=ConnectorProvenance(
                provider="youtube_data_api_v3", access_mode=self.config.access_mode
            ),
            usage=usage_for(*operations),
        )

    async def _video_details(self, ids: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
        if not ids:
            return [], []
        payload = await self.client.get("videos", part=VIDEO_PARTS, id=",".join(ids), maxResults=50)
        by_id = {item.get("id"): item for item in _items(payload)}
        return (
            [normalize_video(by_id[video_id]) for video_id in ids if video_id in by_id],
            [video_id for video_id in ids if video_id not in by_id],
        )

    async def _channel_details(
        self, ids: list[str]
    ) -> tuple[list[dict[str, Any]], list[str]]:
        if not ids:
            return [], []
        payload = await self.client.get("channels", part=CHANNEL_PARTS, id=",".join(ids), maxResults=50)
        by_id = {item.get("id"): item for item in _items(payload)}
        return (
            [normalize_channel(by_id[channel_id]) for channel_id in ids if channel_id in by_id],
            [channel_id for channel_id in ids if channel_id not in by_id],
        )

    async def _search_videos(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "youtube_search_videos"
        query = _string(args, "query")
        limit = _limit(args, 10, 50)
        filters = _search_filters(args, video=True)
        bound = {"query": query, "limit": limit, **filters}
        token = _cursor_token(args, tool, bound)
        payload = await self.client.get(
            "search",
            part="snippet",
            type="video",
            q=query,
            maxResults=limit,
            pageToken=token,
            **_api_search_params(filters),
        )
        ids = [item.get("id", {}).get("videoId") for item in _items(payload)]
        ids = [value for value in ids if isinstance(value, str)]
        videos, missing = await self._video_details(ids)
        next_cursor = _next_cursor(payload, tool, bound)
        warnings = (
            [ConnectorWarning("partial_results", "Some search results are unavailable.")]
            if missing
            else []
        )
        return self._result(
            tool,
            videos,
            ("search.list", "videos.list"),
            next_cursor=next_cursor,
            missing_ids=missing,
            warnings=warnings,
        )

    async def _search_channels(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "youtube_search_channels"
        query = _string(args, "query")
        limit = _limit(args, 10, 50)
        filters = _search_filters(args, video=False)
        bound = {"query": query, "limit": limit, **filters}
        token = _cursor_token(args, tool, bound)
        payload = await self.client.get(
            "search",
            part="snippet",
            type="channel",
            q=query,
            maxResults=limit,
            pageToken=token,
            **_api_search_params(filters),
        )
        ids = [item.get("id", {}).get("channelId") for item in _items(payload)]
        ids = [value for value in ids if isinstance(value, str)]
        channels, missing = await self._channel_details(ids)
        return self._result(
            tool,
            channels,
            ("search.list", "channels.list"),
            next_cursor=_next_cursor(payload, tool, bound),
            missing_ids=missing,
        )

    async def _get_video(self, args: dict[str, Any]) -> ConnectorResult:
        ref = args.get("video_ref", args.get("video_id"))
        if not isinstance(ref, str):
            raise ConnectorExecutionError("invalid_input", "video_ref is required.")
        video_id = parse_video_id(ref)
        videos, missing = await self._video_details([video_id])
        if missing:
            raise ConnectorExecutionError("not_found", "YouTube video was not found.")
        return self._result("youtube_get_video", videos, ("videos.list",))

    async def _get_videos(self, args: dict[str, Any]) -> ConnectorResult:
        refs = args.get("video_refs", args.get("video_ids"))
        if not isinstance(refs, list) or not refs or not all(isinstance(ref, str) for ref in refs):
            raise ConnectorExecutionError("invalid_input", "video_refs must be a non-empty array.")
        ids = list(dict.fromkeys(parse_video_id(ref) for ref in refs))
        if len(ids) > 50:
            raise ConnectorExecutionError("invalid_input", "At most 50 unique videos are allowed.")
        videos, missing = await self._video_details(ids)
        return self._result("youtube_get_videos", videos, ("videos.list",), missing_ids=missing)

    async def _resolve_channel(self, channel_ref: str, language: str | None = None) -> dict[str, Any]:
        parameter, value = parse_channel_ref(channel_ref)
        payload = await self.client.get(
            "channels", part=CHANNEL_PARTS, hl=language, **{parameter: value}
        )
        items = _items(payload)
        if not items:
            raise ConnectorExecutionError("not_found", "YouTube channel was not found.")
        return normalize_channel(items[0])

    async def _get_channel(self, args: dict[str, Any]) -> ConnectorResult:
        channel_ref = _string(args, "channel_ref", fallback="channel_id")
        language = _optional_string(args, "hl")
        channel = await self._resolve_channel(channel_ref, language)
        return self._result("youtube_get_channel", [channel], ("channels.list",))

    async def _list_channel_videos(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "youtube_list_channel_videos"
        limit = _limit(args, 20, 50)
        include_details = args.get("include_details", True)
        if not isinstance(include_details, bool):
            raise ConnectorExecutionError("invalid_input", "include_details must be a boolean.")
        bound = {"limit": limit, "include_details": include_details}
        cursor = args.get("cursor")
        operations: list[str] = []
        if cursor is not None:
            state = decode_cursor(_required_cursor(cursor), tool, bound)
            uploads_id = state.get("uploads_playlist_id")
            if not isinstance(uploads_id, str):
                raise ConnectorExecutionError("invalid_input", "Invalid channel uploads cursor.")
            token = state["token"]
        else:
            channel_ref = _string(args, "channel_ref", fallback="channel_id")
            channel = await self._resolve_channel(channel_ref)
            uploads_id = channel.get("uploads_playlist_id")
            if not uploads_id:
                raise ConnectorExecutionError("not_found", "Channel has no uploads playlist.")
            token = None
            operations.append("channels.list")
        payload = await self.client.get(
            "playlistItems",
            part="snippet,contentDetails",
            playlistId=uploads_id,
            maxResults=limit,
            pageToken=token,
        )
        operations.append("playlistItems.list")
        raw_items = _items(payload)
        ids = [item.get("contentDetails", {}).get("videoId") for item in raw_items]
        ids = [value for value in ids if isinstance(value, str)]
        missing: list[str] = []
        if include_details:
            items, missing = await self._video_details(ids)
            operations.append("videos.list")
        else:
            items = [_normalize_playlist_item(item) for item in raw_items]
        next_token = payload.get("nextPageToken")
        next_cursor = (
            encode_cursor(tool, next_token, bound, uploads_playlist_id=uploads_id)
            if isinstance(next_token, str)
            else None
        )
        return self._result(
            tool,
            items,
            tuple(operations),
            next_cursor=next_cursor,
            missing_ids=missing,
        )

    async def _get_comments(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "youtube_get_comments"
        video_id = args.get("video_id")
        channel_id = args.get("channel_id")
        if (video_id is None) == (channel_id is None):
            raise ConnectorExecutionError(
                "invalid_input", "Provide exactly one of video_id or channel_id."
            )
        target_name = "videoId" if video_id is not None else "allThreadsRelatedToChannelId"
        if video_id is not None:
            target = parse_video_id(video_id)
        else:
            parameter, target = parse_channel_ref(channel_id)
            if parameter != "id":
                raise ConnectorExecutionError(
                    "invalid_input", "channel_id must be a canonical YouTube channel ID."
                )
        limit = _limit(args, 20, 100)
        order = _enum(args, "order", {"time", "relevance"}, "relevance")
        search_terms = _optional_string(args, "search_terms")
        bound = {
            "target_name": target_name,
            "target": target,
            "limit": limit,
            "order": order,
            "search_terms": search_terms,
        }
        payload = await self.client.get(
            "commentThreads",
            part="snippet,replies",
            textFormat="plainText",
            maxResults=limit,
            order=order,
            searchTerms=search_terms,
            pageToken=_cursor_token(args, tool, bound),
            **{target_name: target},
        )
        return self._result(
            tool,
            [normalize_thread(item) for item in _items(payload)],
            ("commentThreads.list",),
            next_cursor=_next_cursor(payload, tool, bound),
        )

    async def _get_comment_replies(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "youtube_get_comment_replies"
        parent_id = _string(args, "parent_comment_id")
        limit = _limit(args, 20, 100)
        bound = {"parent_comment_id": parent_id, "limit": limit}
        payload = await self.client.get(
            "comments",
            part="snippet",
            parentId=parent_id,
            textFormat="plainText",
            maxResults=limit,
            pageToken=_cursor_token(args, tool, bound),
        )
        return self._result(
            tool,
            [normalize_comment(item) for item in _items(payload)],
            ("comments.list",),
            next_cursor=_next_cursor(payload, tool, bound),
        )


def _items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    items = payload.get("items")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ConnectorExecutionError(
            "upstream_schema_changed", "YouTube response is missing a valid items array."
        )
    return items


def _string(args: dict[str, Any], name: str, *, fallback: str | None = None) -> str:
    value = args.get(name, args.get(fallback) if fallback else None)
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError("invalid_input", f"{name} is required.")
    return value.strip()


def _optional_string(args: dict[str, Any], name: str) -> str | None:
    value = args.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError("invalid_input", f"{name} must be a non-empty string.")
    return value.strip()


def _limit(args: dict[str, Any], default: int, maximum: int) -> int:
    value = args.get("limit", default)
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
        raise ConnectorExecutionError("invalid_input", f"limit must be between 1 and {maximum}.")
    return value


def _enum(args: dict[str, Any], name: str, allowed: set[str], default: str) -> str:
    value = args.get(name, default)
    if value not in allowed:
        raise ConnectorExecutionError("invalid_input", f"Invalid {name} value.")
    return value


def _search_filters(args: dict[str, Any], *, video: bool) -> dict[str, Any]:
    allowed_order = {"relevance", "date", "rating", "title", "viewCount"}
    result: dict[str, Any] = {
        "order": _enum(args, "order", allowed_order, "relevance"),
        "region_code": _optional_string(args, "region_code"),
        "relevance_language": _optional_string(args, "relevance_language"),
        "safe_search": _enum(args, "safe_search", {"none", "moderate", "strict"}, "moderate"),
    }
    if result["region_code"] and (
        len(result["region_code"]) != 2 or not result["region_code"].isalpha()
    ):
        raise ConnectorExecutionError("invalid_input", "region_code must be an alpha-2 code.")
    if video:
        result.update(
            {
                "channel_id": _optional_string(args, "channel_id"),
                "published_after": _rfc3339(args, "published_after"),
                "published_before": _rfc3339(args, "published_before"),
                "duration": _enum(args, "duration", {"any", "short", "medium", "long"}, "any"),
                "caption": _enum(args, "caption", {"any", "closedCaption", "none"}, "any"),
                "event_type": _enum(args, "event_type", {"any", "completed", "live", "upcoming"}, "any"),
            }
        )
        if result["published_after"] and result["published_before"] and _parse_rfc3339(
            result["published_after"]
        ) >= _parse_rfc3339(result["published_before"]):
            raise ConnectorExecutionError(
                "invalid_input", "published_after must precede published_before."
            )
    return result


def _rfc3339(args: dict[str, Any], name: str) -> str | None:
    value = _optional_string(args, name)
    if value is None:
        return None
    try:
        _parse_rfc3339(value)
    except ValueError as exc:
        raise ConnectorExecutionError("invalid_input", f"{name} must be RFC3339.") from exc
    return value


def _parse_rfc3339(value: str) -> datetime:
    if "T" not in value:
        raise ValueError("RFC3339 timestamps require a time")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("RFC3339 timestamps require a timezone")
    return parsed


def _api_search_params(filters: dict[str, Any]) -> dict[str, Any]:
    names = {
        "region_code": "regionCode",
        "relevance_language": "relevanceLanguage",
        "safe_search": "safeSearch",
        "channel_id": "channelId",
        "published_after": "publishedAfter",
        "published_before": "publishedBefore",
        "duration": "videoDuration",
        "caption": "videoCaption",
        "event_type": "eventType",
    }
    return {
        names.get(key, key): value
        for key, value in filters.items()
        if value is not None and value != "any"
    }


def _required_cursor(value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise ConnectorExecutionError("invalid_input", "cursor must be a non-empty string.")
    return value


def _cursor_token(args: dict[str, Any], tool: str, bound: dict[str, Any]) -> str | None:
    cursor = args.get("cursor")
    return decode_cursor(_required_cursor(cursor), tool, bound)["token"] if cursor is not None else None


def _next_cursor(payload: dict[str, Any], tool: str, bound: dict[str, Any]) -> str | None:
    token = payload.get("nextPageToken")
    return encode_cursor(tool, token, bound) if isinstance(token, str) else None


def _normalize_playlist_item(item: dict[str, Any]) -> dict[str, Any]:
    snippet = item.get("snippet") or {}
    video_id = (item.get("contentDetails") or {}).get("videoId")
    return {
        "id": item.get("id"),
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}" if video_id else None,
        "title": snippet.get("title"),
        "description": snippet.get("description"),
        "published_at": (item.get("contentDetails") or {}).get("videoPublishedAt"),
        "position": snippet.get("position"),
        "thumbnails": snippet.get("thumbnails") or {},
        "etag": item.get("etag"),
    }
