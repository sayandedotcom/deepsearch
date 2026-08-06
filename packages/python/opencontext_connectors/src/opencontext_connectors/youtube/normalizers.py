import re
from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError

_DURATION = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


def duration_seconds(value: str | None) -> int | None:
    if value is None:
        return None
    match = _DURATION.fullmatch(value)
    if not match:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "YouTube returned an invalid video duration."
        )
    parts = {name: int(amount or 0) for name, amount in match.groupdict().items()}
    return parts["days"] * 86400 + parts["hours"] * 3600 + parts["minutes"] * 60 + parts["seconds"]


def _integer(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "YouTube returned an invalid counter."
        ) from exc


def _topics(value: dict[str, Any]) -> list[str]:
    return list(value.get("topicCategories") or [])


def normalize_video(item: dict[str, Any]) -> dict[str, Any]:
    try:
        video_id = item["id"]
        snippet = item["snippet"]
    except (KeyError, TypeError) as exc:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "YouTube video data is missing required fields."
        ) from exc
    details = item.get("contentDetails") or {}
    statistics = item.get("statistics") or {}
    status = item.get("status") or {}
    live = item.get("liveStreamingDetails") or {}
    return {
        "id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": snippet.get("title"),
        "description": snippet.get("description"),
        "channel_id": snippet.get("channelId"),
        "channel_url": (
            f"https://www.youtube.com/channel/{snippet['channelId']}"
            if snippet.get("channelId")
            else None
        ),
        "channel_title": snippet.get("channelTitle"),
        "published_at": snippet.get("publishedAt"),
        "thumbnails": snippet.get("thumbnails") or {},
        "tags": snippet.get("tags") or [],
        "category_id": snippet.get("categoryId"),
        "duration": details.get("duration"),
        "duration_seconds": duration_seconds(details.get("duration")),
        "definition": details.get("definition"),
        "has_captions": details.get("caption") == "true" if "caption" in details else None,
        "licensed_content": details.get("licensedContent"),
        "privacy_status": status.get("privacyStatus"),
        "embeddable": status.get("embeddable"),
        "made_for_kids": status.get("madeForKids"),
        "live_broadcast_content": snippet.get("liveBroadcastContent"),
        "scheduled_start_time": live.get("scheduledStartTime"),
        "actual_start_time": live.get("actualStartTime"),
        "actual_end_time": live.get("actualEndTime"),
        "concurrent_viewers": _integer(live.get("concurrentViewers")),
        "topics": _topics(item.get("topicDetails") or {}),
        "view_count": _integer(statistics.get("viewCount")),
        "like_count": _integer(statistics.get("likeCount")),
        "comment_count": _integer(statistics.get("commentCount")),
        "etag": item.get("etag"),
    }


def normalize_channel(item: dict[str, Any]) -> dict[str, Any]:
    try:
        channel_id = item["id"]
        snippet = item["snippet"]
    except (KeyError, TypeError) as exc:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "YouTube channel data is missing required fields."
        ) from exc
    statistics = item.get("statistics") or {}
    related = (item.get("contentDetails") or {}).get("relatedPlaylists") or {}
    branding = item.get("brandingSettings") or {}
    hidden = bool(statistics.get("hiddenSubscriberCount", False))
    return {
        "id": channel_id,
        "url": f"https://www.youtube.com/channel/{channel_id}",
        "handle": snippet.get("customUrl") if str(snippet.get("customUrl", "")).startswith("@") else None,
        "custom_url": snippet.get("customUrl"),
        "title": snippet.get("title"),
        "description": snippet.get("description"),
        "published_at": snippet.get("publishedAt"),
        "country": snippet.get("country"),
        "thumbnails": snippet.get("thumbnails") or {},
        "banner_url": (branding.get("image") or {}).get("bannerExternalUrl"),
        "uploads_playlist_id": related.get("uploads"),
        "video_count": _integer(statistics.get("videoCount")),
        "view_count": _integer(statistics.get("viewCount")),
        "subscriber_count": None if hidden else _integer(statistics.get("subscriberCount")),
        "hidden_subscriber_count": hidden,
        "topics": _topics(item.get("topicDetails") or {}),
        "etag": item.get("etag"),
    }


def normalize_comment(item: dict[str, Any]) -> dict[str, Any]:
    snippet = item.get("snippet") or {}
    author_id = (snippet.get("authorChannelId") or {}).get("value")
    return {
        "id": item.get("id"),
        "parent_id": snippet.get("parentId"),
        "author_display_name": snippet.get("authorDisplayName"),
        "author_channel_id": author_id,
        "author_channel_url": (
            f"https://www.youtube.com/channel/{author_id}" if author_id else None
        ),
        "text": snippet.get("textDisplay") or snippet.get("textOriginal"),
        "like_count": _integer(snippet.get("likeCount")),
        "published_at": snippet.get("publishedAt"),
        "updated_at": snippet.get("updatedAt"),
    }


def normalize_thread(item: dict[str, Any]) -> dict[str, Any]:
    snippet = item.get("snippet") or {}
    top = snippet.get("topLevelComment") or {}
    replies = [normalize_comment(reply) for reply in (item.get("replies") or {}).get("comments", [])]
    total = _integer(snippet.get("totalReplyCount")) or 0
    top_comment = normalize_comment(top)
    return {
        "id": item.get("id"),
        "url": (
            f"https://www.youtube.com/watch?v={snippet['videoId']}&lc={top_comment['id']}"
            if snippet.get("videoId") and top_comment.get("id")
            else None
        ),
        "video_id": snippet.get("videoId"),
        "channel_id": snippet.get("channelId"),
        "top_level_comment": top_comment,
        "replies": replies,
        "total_reply_count": total,
        "has_more_replies": total > len(replies),
        "etag": item.get("etag"),
    }
