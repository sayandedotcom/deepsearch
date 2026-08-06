from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError

from opencontext_connectors.reddit.cursors import encode_comment_cursor
from opencontext_connectors.reddit.schemas import (
    RedditComment,
    RedditCommunity,
    RedditContinuation,
    RedditPost,
    RedditUser,
)


def listing_children(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Reddit returned an invalid listing."
        )
    data = payload.get("data")
    children = data.get("children") if isinstance(data, dict) else None
    if not isinstance(children, list):
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Reddit listing is missing children."
        )
    return [child for child in children if isinstance(child, dict)]


def listing_after(payload: Any) -> str | None:
    data = payload.get("data") if isinstance(payload, dict) else None
    after = data.get("after") if isinstance(data, dict) else None
    return after if isinstance(after, str) and after else None


def normalize_post_thing(thing: dict[str, Any]) -> RedditPost:
    data = _thing_data(thing, "t3", "post")
    post_id = _required_string(data, "id", "Reddit post is missing an ID.")
    fullname = _string(data.get("name")) or f"t3_{post_id}"
    permalink = _permalink(data.get("permalink"))
    author = _string(data.get("author"))
    selftext = _string(data.get("selftext"))
    availability = _availability(data, author=author, body=selftext)
    return {
        "id": post_id,
        "fullname": fullname,
        "url": _canonical(permalink) or f"https://www.reddit.com/comments/{post_id}",
        "permalink": permalink,
        "title": _string(data.get("title")),
        "selftext": selftext,
        "outbound_url": _string(data.get("url_overridden_by_dest")) or _external_url(data),
        "author": None if author == "[deleted]" else author,
        "author_fullname": _string(data.get("author_fullname")),
        "subreddit": _string(data.get("subreddit")),
        "subreddit_fullname": _string(data.get("subreddit_id")),
        "created_at": _timestamp(data.get("created_utc")),
        "edited_at": _edited_timestamp(data.get("edited")),
        "score": _integer(data.get("score")),
        "upvote_ratio": _float(data.get("upvote_ratio")),
        "comment_count": _integer(data.get("num_comments")),
        "flair_text": _string(data.get("link_flair_text")),
        "domain": _string(data.get("domain")),
        "is_self": _boolean(data.get("is_self")),
        "over_18": _boolean(data.get("over_18")),
        "spoiler": _boolean(data.get("spoiler")),
        "locked": _boolean(data.get("locked")),
        "stickied": _boolean(data.get("stickied")),
        "archived": _boolean(data.get("archived")),
        "quarantined": _boolean(data.get("quarantine")),
        "distinguished": _string(data.get("distinguished")),
        "crosspost_parent": _string(data.get("crosspost_parent")),
        "thumbnail": _string(data.get("thumbnail")),
        "preview": data.get("preview") if isinstance(data.get("preview"), dict) else None,
        "availability": availability,
    }


def normalize_comment_thing(thing: dict[str, Any], *, depth: int | None = None) -> RedditComment:
    data = _thing_data(thing, "t1", "comment")
    comment_id = _required_string(data, "id", "Reddit comment is missing an ID.")
    fullname = _string(data.get("name")) or f"t1_{comment_id}"
    permalink = _permalink(data.get("permalink"))
    author = _string(data.get("author"))
    body = _string(data.get("body"))
    return {
        "id": comment_id,
        "fullname": fullname,
        "url": _canonical(permalink),
        "permalink": permalink,
        "post_fullname": _string(data.get("link_id")),
        "parent_fullname": _string(data.get("parent_id")),
        "body": body,
        "author": None if author == "[deleted]" else author,
        "author_fullname": _string(data.get("author_fullname")),
        "subreddit": _string(data.get("subreddit")),
        "subreddit_fullname": _string(data.get("subreddit_id")),
        "created_at": _timestamp(data.get("created_utc")),
        "edited_at": _edited_timestamp(data.get("edited")),
        "score": _integer(data.get("score")),
        "flair_text": _string(data.get("author_flair_text")),
        "distinguished": _string(data.get("distinguished")),
        "stickied": _boolean(data.get("stickied")),
        "locked": _boolean(data.get("locked")),
        "collapsed": _boolean(data.get("collapsed")),
        "depth": depth if depth is not None else _integer(data.get("depth")),
        "availability": _availability(data, author=author, body=body),
    }


def normalize_community_thing(thing: dict[str, Any]) -> RedditCommunity:
    data = _thing_data(thing, "t5", "community")
    name = _required_string(data, "display_name", "Reddit community is missing a display name.")
    community_id = _string(data.get("id"))
    return {
        "id": community_id,
        "fullname": _string(data.get("name")) or (f"t5_{community_id}" if community_id else None),
        "name": name,
        "url": f"https://www.reddit.com/r/{name}",
        "title": _string(data.get("title")),
        "description": _string(data.get("public_description")),
        "description_markdown": _string(data.get("description")),
        "created_at": _timestamp(data.get("created_utc")),
        "language": _string(data.get("lang")),
        "subscribers": _integer(data.get("subscribers")),
        "active_users": _integer(data.get("accounts_active")),
        "over_18": _boolean(data.get("over18")),
        "quarantined": _boolean(data.get("quarantine")),
        "type": _string(data.get("subreddit_type")),
        "submission_type": _string(data.get("submission_type")),
        "allow_images": _boolean(data.get("allow_images")),
        "allow_videos": _boolean(data.get("allow_videos")),
        "icon_url": _string(data.get("community_icon")) or _string(data.get("icon_img")),
        "banner_url": _string(data.get("banner_background_image"))
        or _string(data.get("banner_img")),
    }


def normalize_user_thing(thing: dict[str, Any]) -> RedditUser:
    data = _thing_data(thing, "t2", "user")
    username = _required_string(data, "name", "Reddit user is missing a username.")
    user_id = _string(data.get("id"))
    subreddit = data.get("subreddit") if isinstance(data.get("subreddit"), dict) else {}
    return {
        "id": user_id,
        "fullname": _string(data.get("name_prefixed")) or (f"t2_{user_id}" if user_id else None),
        "username": username,
        "url": f"https://www.reddit.com/user/{username}",
        "created_at": _timestamp(data.get("created_utc")),
        "link_karma": _integer(data.get("link_karma")),
        "comment_karma": _integer(data.get("comment_karma")),
        "total_karma": _integer(data.get("total_karma")),
        "awardee_karma": _integer(data.get("awardee_karma")),
        "awarder_karma": _integer(data.get("awarder_karma")),
        "verified": _boolean(data.get("verified")),
        "is_employee": _boolean(data.get("is_employee")),
        "is_mod": _boolean(data.get("is_mod")),
        "has_verified_email": _boolean(data.get("has_verified_email")),
        "suspended": _boolean(data.get("is_suspended")),
        "icon_url": _string(data.get("icon_img")) or _string(subreddit.get("icon_img")),
        "banner_url": _string(subreddit.get("banner_img")),
    }


def normalize_comment_tree(
    payload: Any,
    *,
    link_id: str,
    sort: str,
    depth: int | None,
    include_over_18: bool,
) -> tuple[RedditPost, list[RedditComment], list[RedditContinuation]]:
    if not isinstance(payload, list) or len(payload) < 2:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Reddit returned an invalid comment tree."
        )
    posts = listing_children(payload[0])
    if not posts:
        raise ConnectorExecutionError("not_found", "Reddit post was not found.")
    post = normalize_post_thing(posts[0])
    nodes: list[RedditComment] = []
    continuations: list[RedditContinuation] = []
    for thing in listing_children(payload[1]):
        _walk_comment(
            thing,
            nodes=nodes,
            continuations=continuations,
            link_id=link_id,
            sort=sort,
            requested_depth=depth,
            include_over_18=include_over_18,
            depth=0,
        )
    return post, nodes, continuations


def normalize_more_children(
    payload: Any,
    *,
    link_id: str,
    sort: str,
    depth: int | None,
    include_over_18: bool,
) -> tuple[list[RedditComment], list[RedditContinuation]]:
    json_data = payload.get("json") if isinstance(payload, dict) else None
    data = json_data.get("data") if isinstance(json_data, dict) else None
    things = data.get("things") if isinstance(data, dict) else None
    if not isinstance(things, list):
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Reddit returned invalid additional comments."
        )
    nodes: list[RedditComment] = []
    continuations: list[RedditContinuation] = []
    for thing in things:
        if not isinstance(thing, dict):
            continue
        kind = thing.get("kind")
        if kind == "t1":
            nodes.append(normalize_comment_thing(thing))
        elif kind == "more":
            continuation = _continuation(
                thing,
                link_id=link_id,
                sort=sort,
                depth=depth,
                include_over_18=include_over_18,
            )
            if continuation:
                continuations.append(continuation)
    return nodes, continuations


def _walk_comment(
    thing: dict[str, Any],
    *,
    nodes: list[RedditComment],
    continuations: list[RedditContinuation],
    link_id: str,
    sort: str,
    requested_depth: int | None,
    include_over_18: bool,
    depth: int,
) -> None:
    kind = thing.get("kind")
    if kind == "more":
        continuation = _continuation(
            thing,
            link_id=link_id,
            sort=sort,
            depth=requested_depth,
            include_over_18=include_over_18,
        )
        if continuation:
            continuations.append(continuation)
        return
    if kind != "t1":
        return
    nodes.append(normalize_comment_thing(thing, depth=depth))
    data = thing.get("data") if isinstance(thing.get("data"), dict) else {}
    replies = data.get("replies")
    if isinstance(replies, dict):
        for child in listing_children(replies):
            _walk_comment(
                child,
                nodes=nodes,
                continuations=continuations,
                link_id=link_id,
                sort=sort,
                requested_depth=requested_depth,
                include_over_18=include_over_18,
                depth=depth + 1,
            )


def _continuation(
    thing: dict[str, Any],
    *,
    link_id: str,
    sort: str,
    depth: int | None,
    include_over_18: bool,
) -> RedditContinuation | None:
    data = thing.get("data") if isinstance(thing.get("data"), dict) else {}
    children = [
        child.lower() for child in data.get("children") or [] if isinstance(child, str) and child
    ][:100]
    if not children:
        return None
    return {
        "count": _integer(data.get("count")),
        "parent_fullname": _string(data.get("parent_id")),
        "child_count": len(children),
        "cursor": encode_comment_cursor(
            link_id=link_id,
            children=children,
            sort=sort,
            depth=depth,
            include_over_18=include_over_18,
        ),
    }


def _thing_data(thing: dict[str, Any], kind: str, label: str) -> dict[str, Any]:
    data = thing.get("data") if isinstance(thing, dict) else None
    if thing.get("kind") != kind or not isinstance(data, dict):
        raise ConnectorExecutionError(
            "upstream_schema_changed", f"Reddit returned an invalid {label}."
        )
    return data


def _required_string(data: dict[str, Any], key: str, message: str) -> str:
    value = _string(data.get(key))
    if value is None:
        raise ConnectorExecutionError("upstream_schema_changed", message)
    return value


def _string(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _integer(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Reddit returned an invalid counter."
        ) from exc


def _float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Reddit returned an invalid numeric value."
        ) from exc


def _boolean(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _timestamp(value: Any) -> str | None:
    numeric = _float(value)
    if numeric is None:
        return None
    from datetime import datetime, timezone

    try:
        return datetime.fromtimestamp(numeric, timezone.utc).isoformat().replace("+00:00", "Z")
    except (OverflowError, OSError, ValueError) as exc:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Reddit returned an invalid timestamp."
        ) from exc


def _edited_timestamp(value: Any) -> str | None:
    if value is False or value is None:
        return None
    return _timestamp(value)


def _permalink(value: Any) -> str | None:
    path = _string(value)
    if not path:
        return None
    return path if path.startswith("/") else f"/{path}"


def _canonical(permalink: str | None) -> str | None:
    return f"https://www.reddit.com{permalink}" if permalink else None


def _external_url(data: dict[str, Any]) -> str | None:
    value = _string(data.get("url"))
    permalink = _canonical(_permalink(data.get("permalink")))
    return value if value and value != permalink else None


def _availability(data: dict[str, Any], *, author: str | None, body: str | None) -> str:
    if author == "[deleted]" or body == "[deleted]":
        return "deleted"
    if body == "[removed]" or data.get("removed_by_category"):
        return "removed"
    return "available"
