from typing import Any

from opencontext_connector_sdk import ConnectorExecutionError, ConnectorWarning


def normalize_post(
    item: dict[str, Any],
    includes: dict[str, Any] | None = None,
    *,
    include_provider_data: bool = False,
) -> dict[str, Any]:
    post_id = _required_string(item, "id", "X Post data is missing an ID.")
    author_id = _optional_string(item.get("author_id"))
    attachments = item.get("attachments") if isinstance(item.get("attachments"), dict) else {}
    referenced = item.get("referenced_tweets") if isinstance(item.get("referenced_tweets"), list) else []
    normalized = {
        "id": post_id,
        "url": f"https://x.com/i/web/status/{post_id}",
        "text": _optional_string(item.get("text")),
        "author_id": author_id,
        "author": _included_user(includes, author_id),
        "conversation_id": _optional_string(item.get("conversation_id")),
        "created_at": _optional_string(item.get("created_at")),
        "lang": _optional_string(item.get("lang")),
        "source": _optional_string(item.get("source")),
        "possibly_sensitive": item.get("possibly_sensitive"),
        "public_metrics": item.get("public_metrics") if isinstance(item.get("public_metrics"), dict) else {},
        "referenced_posts": [
            {"type": ref.get("type"), "id": ref.get("id")}
            for ref in referenced
            if isinstance(ref, dict) and isinstance(ref.get("id"), str)
        ],
        "media": _included_media(includes, attachments.get("media_keys")),
        "withheld": item.get("withheld") if isinstance(item.get("withheld"), dict) else None,
    }
    if include_provider_data:
        normalized["provider_data"] = item
    return normalized


def normalize_user(item: dict[str, Any], *, include_provider_data: bool = False) -> dict[str, Any]:
    user_id = _required_string(item, "id", "X user data is missing an ID.")
    username = _optional_string(item.get("username"))
    normalized = {
        "id": user_id,
        "username": username,
        "url": f"https://x.com/{username}" if username else None,
        "name": _optional_string(item.get("name")),
        "description": _optional_string(item.get("description")),
        "created_at": _optional_string(item.get("created_at")),
        "location": _optional_string(item.get("location")),
        "profile_image_url": _optional_string(item.get("profile_image_url")),
        "protected": item.get("protected"),
        "verified": item.get("verified"),
        "verified_type": _optional_string(item.get("verified_type")),
        "public_metrics": item.get("public_metrics") if isinstance(item.get("public_metrics"), dict) else {},
        "pinned_post_id": _optional_string(item.get("pinned_tweet_id")),
        "withheld": item.get("withheld") if isinstance(item.get("withheld"), dict) else None,
    }
    if include_provider_data:
        normalized["provider_data"] = item
    return normalized


def normalize_list(
    item: dict[str, Any],
    includes: dict[str, Any] | None = None,
    *,
    include_provider_data: bool = False,
) -> dict[str, Any]:
    list_id = _required_string(item, "id", "X List data is missing an ID.")
    owner_id = _optional_string(item.get("owner_id"))
    normalized = {
        "id": list_id,
        "url": f"https://x.com/i/lists/{list_id}",
        "name": _optional_string(item.get("name")),
        "description": _optional_string(item.get("description")),
        "owner_id": owner_id,
        "owner": _included_user(includes, owner_id),
        "created_at": _optional_string(item.get("created_at")),
        "private": item.get("private"),
        "follower_count": _optional_int(item.get("follower_count")),
        "member_count": _optional_int(item.get("member_count")),
    }
    if include_provider_data:
        normalized["provider_data"] = item
    return normalized


def warnings_from_errors(payload: dict[str, Any]) -> list[ConnectorWarning]:
    errors = payload.get("errors")
    if not isinstance(errors, list):
        return []
    warnings: list[ConnectorWarning] = []
    for error in errors:
        if isinstance(error, dict):
            title = error.get("title") if isinstance(error.get("title"), str) else "Partial result"
            detail = error.get("detail") if isinstance(error.get("detail"), str) else title
            warnings.append(ConnectorWarning("partial_results", detail))
    return warnings


def _included_user(includes: dict[str, Any] | None, user_id: str | None) -> dict[str, Any] | None:
    if not user_id or not isinstance(includes, dict):
        return None
    for user in includes.get("users") or []:
        if isinstance(user, dict) and user.get("id") == user_id:
            return normalize_user(user)
    return None


def _included_media(includes: dict[str, Any] | None, media_keys: Any) -> list[dict[str, Any]]:
    if not isinstance(includes, dict) or not isinstance(media_keys, list):
        return []
    wanted = {key for key in media_keys if isinstance(key, str)}
    return [
        media
        for media in includes.get("media") or []
        if isinstance(media, dict) and media.get("media_key") in wanted
    ]


def _required_string(item: dict[str, Any], name: str, message: str) -> str:
    value = item.get(name)
    if not isinstance(value, str) or not value:
        raise ConnectorExecutionError("upstream_schema_changed", message)
    return value


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ConnectorExecutionError("upstream_schema_changed", "X returned an invalid counter.") from exc
