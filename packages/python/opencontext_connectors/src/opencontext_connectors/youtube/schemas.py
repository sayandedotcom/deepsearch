"""Stable public result shapes for the YouTube connector.

Runtime validation lives at the tool boundary; these types keep integrations and
normalizers explicit without exposing provider response types.
"""

from typing import Any, TypedDict


class YouTubeVideo(TypedDict, total=False):
    id: str
    url: str
    title: str | None
    description: str | None
    channel_id: str | None
    channel_url: str | None
    published_at: str | None
    duration: str | None
    duration_seconds: int | None
    view_count: int | None
    like_count: int | None
    comment_count: int | None
    etag: str | None
    thumbnails: dict[str, Any]


class YouTubeChannel(TypedDict, total=False):
    id: str
    url: str
    handle: str | None
    title: str | None
    description: str | None
    uploads_playlist_id: str | None
    video_count: int | None
    view_count: int | None
    subscriber_count: int | None
    hidden_subscriber_count: bool
    etag: str | None


class YouTubeComment(TypedDict, total=False):
    id: str | None
    parent_id: str | None
    author_display_name: str | None
    author_channel_id: str | None
    author_channel_url: str | None
    text: str | None
    like_count: int | None
    published_at: str | None
    updated_at: str | None


class YouTubeCommentThread(TypedDict, total=False):
    id: str | None
    url: str | None
    video_id: str | None
    channel_id: str | None
    top_level_comment: YouTubeComment
    replies: list[YouTubeComment]
    total_reply_count: int
    has_more_replies: bool


class YouTubeTranscriptSegment(TypedDict):
    start_ms: int
    duration_ms: int
    text: str


class YouTubeTranscript(TypedDict, total=False):
    video_id: str
    language: str
    access_mode: str
    translated: bool
    segments: list[YouTubeTranscriptSegment]
