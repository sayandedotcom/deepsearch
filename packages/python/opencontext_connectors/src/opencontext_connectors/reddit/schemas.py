from typing import Any, TypedDict


class RedditPost(TypedDict, total=False):
    id: str
    fullname: str
    url: str
    permalink: str | None
    title: str | None
    selftext: str | None
    outbound_url: str | None
    author: str | None
    author_fullname: str | None
    subreddit: str | None
    subreddit_fullname: str | None
    created_at: str | None
    edited_at: str | None
    score: int | None
    upvote_ratio: float | None
    comment_count: int | None
    over_18: bool | None
    availability: str


class RedditComment(TypedDict, total=False):
    id: str
    fullname: str
    url: str | None
    permalink: str | None
    post_fullname: str | None
    parent_fullname: str | None
    body: str | None
    author: str | None
    author_fullname: str | None
    subreddit: str | None
    created_at: str | None
    edited_at: str | None
    score: int | None
    depth: int | None
    availability: str


class RedditCommunity(TypedDict, total=False):
    id: str | None
    fullname: str | None
    name: str
    url: str
    title: str | None
    description: str | None
    created_at: str | None
    subscribers: int | None
    active_users: int | None
    over_18: bool | None
    quarantined: bool | None
    type: str | None


class RedditUser(TypedDict, total=False):
    id: str | None
    fullname: str | None
    username: str
    url: str
    created_at: str | None
    link_karma: int | None
    comment_karma: int | None
    total_karma: int | None
    suspended: bool | None


class RedditContinuation(TypedDict, total=False):
    count: int | None
    parent_fullname: str | None
    child_count: int
    cursor: str


class RedditCommentTreePage(TypedDict, total=False):
    post: RedditPost
    comments: list[RedditComment]
    parent_edges: list[dict[str, str | None]]
    continuations: list[RedditContinuation]
    sort: str
    focus_comment_id: str | None
    complete: bool
    completeness_reasons: list[str]
    provider_data: dict[str, Any]
