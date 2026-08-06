from collections.abc import Awaitable, Callable
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from opencontext_connector_sdk import (
    Connector,
    ConnectorExecutionError,
    ConnectorProvenance,
    ConnectorResult,
    ConnectorWarning,
    ToolContext,
)

from opencontext_connectors.x.client import XClient
from opencontext_connectors.x.config import XConfig
from opencontext_connectors.x.cursors import decode_cursor, encode_cursor
from opencontext_connectors.x.identifiers import parse_list_id, parse_post_id, parse_user_ref
from opencontext_connectors.x.manifest import manifest
from opencontext_connectors.x.normalizers import (
    normalize_list,
    normalize_post,
    normalize_user,
    warnings_from_errors,
)
from opencontext_connectors.x.quota import estimate_cost, usage_for

POST_FIELDS = {
    "article",
    "attachments",
    "author_id",
    "card_uri",
    "community_id",
    "context_annotations",
    "conversation_id",
    "created_at",
    "display_text_range",
    "edit_controls",
    "edit_history_tweet_ids",
    "entities",
    "geo",
    "id",
    "in_reply_to_user_id",
    "lang",
    "possibly_sensitive",
    "public_metrics",
    "referenced_tweets",
    "reply_settings",
    "source",
    "text",
    "withheld",
}
DEFAULT_POST_FIELDS = {
    "attachments",
    "author_id",
    "conversation_id",
    "created_at",
    "id",
    "lang",
    "possibly_sensitive",
    "public_metrics",
    "referenced_tweets",
    "source",
    "text",
    "withheld",
}
EXPANSIONS = {
    "attachments.media_keys",
    "attachments.poll_ids",
    "author_id",
    "edit_history_tweet_ids",
    "entities.mentions.username",
    "geo.place_id",
    "in_reply_to_user_id",
    "referenced_tweets.id",
    "referenced_tweets.id.author_id",
}
DEFAULT_EXPANSIONS = {"attachments.media_keys", "author_id", "referenced_tweets.id"}
USER_FIELDS = {
    "affiliation",
    "connection_status",
    "created_at",
    "description",
    "entities",
    "id",
    "is_identity_verified",
    "location",
    "most_recent_tweet_id",
    "name",
    "pinned_tweet_id",
    "profile_banner_url",
    "profile_image_url",
    "protected",
    "public_metrics",
    "subscription",
    "url",
    "username",
    "verified",
    "verified_followers_count",
    "verified_type",
    "withheld",
}
DEFAULT_USER_FIELDS = {
    "created_at",
    "description",
    "id",
    "location",
    "name",
    "pinned_tweet_id",
    "profile_image_url",
    "protected",
    "public_metrics",
    "username",
    "verified",
    "verified_type",
    "withheld",
}
MEDIA_FIELDS = {
    "alt_text",
    "duration_ms",
    "height",
    "media_key",
    "preview_image_url",
    "public_metrics",
    "type",
    "url",
    "variants",
    "width",
}
DEFAULT_MEDIA_FIELDS = {"alt_text", "height", "media_key", "preview_image_url", "type", "url", "width"}
LIST_FIELDS = {"created_at", "description", "follower_count", "id", "member_count", "name", "owner_id", "private"}
DEFAULT_LIST_FIELDS = LIST_FIELDS


class XConnector(Connector):
    def __init__(self, config: XConfig | None = None, client: XClient | None = None) -> None:
        self.config = config or XConfig.from_env()
        self.client = client or XClient(self.config)

    def manifest(self):  # type intentionally inferred for compatibility with the SDK
        return manifest(self.config.access_mode)

    async def close(self) -> None:
        await self.client.close()

    async def execute(
        self, tool: str, arguments: dict[str, Any], context: ToolContext | None = None
    ) -> ConnectorResult:
        handlers: dict[str, Callable[[dict[str, Any]], Awaitable[ConnectorResult]]] = {
            "x_search_recent_posts": self._search_recent_posts,
            "x_search_all_posts": self._search_all_posts,
            "x_get_post": self._get_post,
            "x_get_posts": self._get_posts,
            "x_get_conversation": self._get_conversation,
            "x_get_user": self._get_user,
            "x_get_user_posts": self._get_user_posts,
            "x_get_user_mentions": self._get_user_mentions,
            "x_get_list": self._get_list,
            "x_get_list_posts": self._get_list_posts,
            "x_get_list_members": self._get_list_members,
        }
        handler = handlers.get(tool)
        if handler is None:
            raise ConnectorExecutionError("invalid_input", f"Unknown X tool: {tool}.")
        if not isinstance(arguments, dict):
            raise ConnectorExecutionError("invalid_input", "Tool arguments must be an object.")
        return await handler(arguments)

    def _result(
        self,
        tool: str,
        items: list[dict[str, Any]],
        *,
        requests: int = 1,
        posts: int = 0,
        users: int = 0,
        lists: int = 0,
        next_cursor: str | None = None,
        missing_ids: list[str] | None = None,
        warnings: list[ConnectorWarning] | None = None,
    ) -> ConnectorResult:
        return ConnectorResult(
            connector="x",
            tool=tool,
            items=items,
            next_cursor=next_cursor,
            has_more=next_cursor is not None,
            missing_ids=missing_ids or [],
            warnings=warnings or [],
            provenance=ConnectorProvenance(provider="x_api_v2", access_mode=self.config.access_mode),
            usage=usage_for(self.config, requests=requests, posts=posts, users=users, lists=lists),
        )

    async def _search_recent_posts(self, args: dict[str, Any]) -> ConnectorResult:
        return await self._search_posts("x_search_recent_posts", "tweets/search/recent", args)

    async def _search_all_posts(self, args: dict[str, Any]) -> ConnectorResult:
        self.config.require_full_archive()
        return await self._search_posts("x_search_all_posts", "tweets/search/all", args)

    async def _search_posts(self, tool: str, path: str, args: dict[str, Any]) -> ConnectorResult:
        query = _string(args, "query", max_length=4096)
        limit = _limit(args, 25, 100, minimum=10)
        filters = _search_filters(args, limit=limit, query=query)
        bound = {**filters, "fields": _field_bound(args)}
        self._check_cost(args, posts=limit)
        payload, rate = await self.client.get(
            path,
            query=query,
            max_results=limit,
            next_token=_cursor_token(args, tool, bound),
            **_api_search_params(filters),
            **_post_params(args),
        )
        posts = _data(payload)
        next_cursor = _next_cursor(payload, tool, bound)
        items = [
            normalize_post(post, payload.get("includes"), include_provider_data=_provider(args))
            for post in posts
        ]
        warnings = warnings_from_errors(payload)
        _append_rate_limit(items, rate)
        return self._result(
            tool,
            items,
            posts=len(items),
            next_cursor=next_cursor,
            warnings=warnings,
        )

    async def _get_post(self, args: dict[str, Any]) -> ConnectorResult:
        post_id = parse_post_id(_string(args, "post_ref", fallback="post_id"))
        self._check_cost(args, posts=1)
        payload, rate = await self.client.get(f"tweets/{post_id}", **_post_params(args))
        item = payload.get("data")
        if not isinstance(item, dict):
            raise ConnectorExecutionError("not_found", "X Post was not found.")
        normalized = normalize_post(item, payload.get("includes"), include_provider_data=_provider(args))
        _append_rate_limit([normalized], rate)
        return self._result("x_get_post", [normalized], posts=1, warnings=warnings_from_errors(payload))

    async def _get_posts(self, args: dict[str, Any]) -> ConnectorResult:
        refs = args.get("post_refs", args.get("post_ids"))
        if not isinstance(refs, list) or not refs or not all(isinstance(ref, str) for ref in refs):
            raise ConnectorExecutionError("invalid_input", "post_refs must be a non-empty array.")
        ids = list(dict.fromkeys(parse_post_id(ref) for ref in refs))
        if len(ids) > 100:
            raise ConnectorExecutionError("invalid_input", "At most 100 unique Posts are allowed.")
        self._check_cost(args, posts=len(ids))
        payload, rate = await self.client.get("tweets", ids=",".join(ids), **_post_params(args))
        by_id = {item.get("id"): item for item in _data(payload)}
        items = [
            normalize_post(by_id[post_id], payload.get("includes"), include_provider_data=_provider(args))
            for post_id in ids
            if post_id in by_id
        ]
        missing = [post_id for post_id in ids if post_id not in by_id]
        _append_rate_limit(items, rate)
        return self._result(
            "x_get_posts",
            items,
            posts=len(items),
            missing_ids=missing,
            warnings=warnings_from_errors(payload),
        )

    async def _get_conversation(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "x_get_conversation"
        scope = _enum(args, "scope", {"recent", "all"}, "recent")
        limit = _limit(args, 25, 100, minimum=10)
        include_provider_data = _provider(args)
        bound = {"scope": scope, "limit": limit, "fields": _field_bound(args)}
        cursor = args.get("cursor")
        requests = 1
        if cursor is not None:
            state = decode_cursor(_required_cursor(cursor), tool, bound)
            conversation_id = _state_string(state, "conversation_id")
            token = state["token"]
        else:
            post_id = parse_post_id(_string(args, "post_ref", fallback="post_id"))
            self._check_cost(args, posts=limit + 1)
            root_payload, _rate = await self.client.get(
                f"tweets/{post_id}", **_post_params(args, require_conversation=True)
            )
            root = root_payload.get("data")
            if not isinstance(root, dict):
                raise ConnectorExecutionError("not_found", "X Post was not found.")
            conversation_id = root.get("conversation_id") if isinstance(root.get("conversation_id"), str) else post_id
            token = None
            requests = 2
        if scope == "all":
            self.config.require_full_archive()
        path = "tweets/search/all" if scope == "all" else "tweets/search/recent"
        payload, rate = await self.client.get(
            path,
            query=f"conversation_id:{conversation_id}",
            max_results=limit,
            next_token=token,
            **_post_params(args),
        )
        posts = [
            normalize_post(post, payload.get("includes"), include_provider_data=include_provider_data)
            for post in _data(payload)
        ]
        edges = _reply_edges(posts)
        unresolved = sorted(
            {
                edge["parent_id"]
                for edge in edges
                if edge["parent_id"] not in {post["id"] for post in posts}
            }
        )
        next_token = _meta(payload).get("next_token")
        next_cursor = (
            encode_cursor(tool, next_token, bound, conversation_id=conversation_id)
            if isinstance(next_token, str)
            else None
        )
        item = {
            "conversation_id": conversation_id,
            "scope": scope,
            "posts": posts,
            "reply_edges": edges,
            "unresolved_parent_ids": unresolved,
            "complete": False if scope == "recent" or next_cursor else None,
        }
        if rate:
            item["rate_limit"] = rate
        warnings = warnings_from_errors(payload)
        if scope == "recent":
            warnings.append(
                ConnectorWarning(
                    "window_limited",
                    "Recent conversation results cover only the provider's recent search window.",
                )
            )
        return self._result(
            tool,
            [item],
            requests=requests,
            posts=len(posts) + (1 if cursor is None else 0),
            next_cursor=next_cursor,
            warnings=warnings,
        )

    async def _get_user(self, args: dict[str, Any]) -> ConnectorResult:
        kind, value = parse_user_ref(_string(args, "user_ref", fallback="username"))
        self._check_cost(args, users=1)
        path = f"users/{value}" if kind == "id" else f"users/by/username/{value}"
        payload, rate = await self.client.get(path, **_user_params())
        item = payload.get("data")
        if not isinstance(item, dict):
            raise ConnectorExecutionError("not_found", "X user was not found.")
        normalized = normalize_user(item, include_provider_data=_provider(args))
        _append_rate_limit([normalized], rate)
        return self._result("x_get_user", [normalized], users=1, warnings=warnings_from_errors(payload))

    async def _get_user_posts(self, args: dict[str, Any]) -> ConnectorResult:
        return await self._user_timeline("x_get_user_posts", "tweets", args)

    async def _get_user_mentions(self, args: dict[str, Any]) -> ConnectorResult:
        return await self._user_timeline("x_get_user_mentions", "mentions", args)

    async def _user_timeline(self, tool: str, endpoint: str, args: dict[str, Any]) -> ConnectorResult:
        limit = _limit(args, 25, 100, minimum=5)
        filters = _timeline_filters(args, limit=limit)
        bound = {**filters, "fields": _field_bound(args)}
        cursor = args.get("cursor")
        requests = 1
        if cursor is not None:
            state = decode_cursor(_required_cursor(cursor), tool, bound)
            user_id = _state_string(state, "user_id")
            token = state["token"]
            self._check_cost(args, posts=limit)
        else:
            kind, value = parse_user_ref(_string(args, "user_ref", fallback="username"))
            if kind == "id":
                user_id = value
                self._check_cost(args, posts=limit)
            else:
                self._check_cost(args, posts=limit, users=1)
                user = await self._resolve_user_id(value)
                user_id = user["id"]
                requests = 2
            token = None
        payload, rate = await self.client.get(
            f"users/{user_id}/{endpoint}",
            max_results=limit,
            pagination_token=token,
            **_api_timeline_params(filters),
            **_post_params(args),
        )
        items = [
            normalize_post(post, payload.get("includes"), include_provider_data=_provider(args))
            for post in _data(payload)
        ]
        next_token = _meta(payload).get("next_token")
        next_cursor = (
            encode_cursor(tool, next_token, bound, user_id=user_id) if isinstance(next_token, str) else None
        )
        _append_rate_limit(items, rate)
        return self._result(
            tool,
            items,
            requests=requests,
            posts=len(items),
            next_cursor=next_cursor,
            warnings=warnings_from_errors(payload),
        )

    async def _get_list(self, args: dict[str, Any]) -> ConnectorResult:
        list_id = parse_list_id(_string(args, "list_ref", fallback="list_id"))
        self._check_cost(args, lists=1)
        payload, rate = await self.client.get(
            f"lists/{list_id}",
            **_list_params(),
        )
        item = payload.get("data")
        if not isinstance(item, dict):
            raise ConnectorExecutionError("not_found", "X List was not found.")
        normalized = normalize_list(item, payload.get("includes"), include_provider_data=_provider(args))
        _append_rate_limit([normalized], rate)
        return self._result("x_get_list", [normalized], lists=1, warnings=warnings_from_errors(payload))

    async def _get_list_posts(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "x_get_list_posts"
        limit = _limit(args, 25, 100, minimum=5)
        list_id = parse_list_id(_string(args, "list_ref", fallback="list_id"))
        filters = {"list_id": list_id, "limit": limit, "fields": _field_bound(args)}
        self._check_cost(args, posts=limit)
        payload, rate = await self.client.get(
            f"lists/{list_id}/tweets",
            max_results=limit,
            pagination_token=_cursor_token(args, tool, filters),
            **_post_params(args),
        )
        items = [
            normalize_post(post, payload.get("includes"), include_provider_data=_provider(args))
            for post in _data(payload)
        ]
        _append_rate_limit(items, rate)
        return self._result(
            tool,
            items,
            posts=len(items),
            next_cursor=_next_cursor(payload, tool, filters),
            warnings=warnings_from_errors(payload),
        )

    async def _get_list_members(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "x_get_list_members"
        limit = _limit(args, 10, 100, minimum=1)
        list_id = parse_list_id(_string(args, "list_ref", fallback="list_id"))
        filters = {"list_id": list_id, "limit": limit}
        self._check_cost(args, users=limit)
        payload, rate = await self.client.get(
            f"lists/{list_id}/members",
            max_results=limit,
            pagination_token=_cursor_token(args, tool, filters),
            **_user_params(),
        )
        items = [normalize_user(user, include_provider_data=_provider(args)) for user in _data(payload)]
        _append_rate_limit(items, rate)
        return self._result(
            tool,
            items,
            users=len(items),
            next_cursor=_next_cursor(payload, tool, filters),
            warnings=warnings_from_errors(payload),
        )

    async def _resolve_user_id(self, username: str) -> dict[str, Any]:
        payload, _rate = await self.client.get(f"users/by/username/{username}", **_user_params())
        item = payload.get("data")
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ConnectorExecutionError("not_found", "X user was not found.")
        return item

    def _check_cost(self, args: dict[str, Any], *, posts: int = 0, users: int = 0, lists: int = 0) -> None:
        ceiling = _cost_ceiling(args, self.config.default_max_cost_usd)
        if ceiling is None:
            raise ConnectorExecutionError(
                "cost_limit_required",
                "max_cost_usd is required for X requests unless X_DEFAULT_MAX_COST_USD is configured.",
            )
        estimate = estimate_cost(self.config, posts=posts, users=users, lists=lists)
        if estimate > ceiling:
            raise ConnectorExecutionError(
                "cost_limit_exceeded",
                "Estimated X API cost exceeds max_cost_usd.",
                details={"estimated_cost_usd": str(estimate), "max_cost_usd": str(ceiling)},
            )


def _data(payload: dict[str, Any]) -> list[dict[str, Any]]:
    data = payload.get("data", [])
    if data is None:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list) and all(isinstance(item, dict) for item in data):
        return data
    raise ConnectorExecutionError("upstream_schema_changed", "X response is missing valid data.")


def _meta(payload: dict[str, Any]) -> dict[str, Any]:
    meta = payload.get("meta")
    return meta if isinstance(meta, dict) else {}


def _string(
    args: dict[str, Any], name: str, *, fallback: str | None = None, max_length: int | None = None
) -> str:
    value = args.get(name, args.get(fallback) if fallback else None)
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError("invalid_input", f"{name} is required.")
    result = value.strip()
    if max_length is not None and len(result) > max_length:
        raise ConnectorExecutionError("invalid_input", f"{name} is too long.")
    return result


def _optional_string(args: dict[str, Any], name: str) -> str | None:
    value = args.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError("invalid_input", f"{name} must be a non-empty string.")
    return value.strip()


def _limit(args: dict[str, Any], default: int, maximum: int, *, minimum: int) -> int:
    value = args.get("limit", default)
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ConnectorExecutionError(
            "invalid_input", f"limit must be between {minimum} and {maximum}."
        )
    return value


def _enum(args: dict[str, Any], name: str, allowed: set[str], default: str) -> str:
    value = args.get(name, default)
    if value not in allowed:
        raise ConnectorExecutionError("invalid_input", f"Invalid {name} value.")
    return value


def _provider(args: dict[str, Any]) -> bool:
    value = args.get("include_provider_data", False)
    if not isinstance(value, bool):
        raise ConnectorExecutionError("invalid_input", "include_provider_data must be a boolean.")
    return value


def _search_filters(args: dict[str, Any], *, limit: int, query: str) -> dict[str, Any]:
    filters = {
        "query": query,
        "limit": limit,
        "start_time": _rfc3339(args, "start_time"),
        "end_time": _rfc3339(args, "end_time"),
        "since_id": _post_id_filter(args, "since_id"),
        "until_id": _post_id_filter(args, "until_id"),
        "sort_order": _enum(args, "sort_order", {"recency", "relevancy"}, "recency"),
    }
    _validate_time_range(filters)
    return filters


def _timeline_filters(args: dict[str, Any], *, limit: int) -> dict[str, Any]:
    filters: dict[str, Any] = {
        "limit": limit,
        "start_time": _rfc3339(args, "start_time"),
        "end_time": _rfc3339(args, "end_time"),
        "since_id": _post_id_filter(args, "since_id"),
        "until_id": _post_id_filter(args, "until_id"),
        "exclude": _exclude(args),
    }
    _validate_time_range(filters)
    return filters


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


def _validate_time_range(filters: dict[str, Any]) -> None:
    start = filters.get("start_time")
    end = filters.get("end_time")
    if isinstance(start, str) and isinstance(end, str) and _parse_rfc3339(start) >= _parse_rfc3339(end):
        raise ConnectorExecutionError("invalid_input", "start_time must precede end_time.")


def _post_id_filter(args: dict[str, Any], name: str) -> str | None:
    value = _optional_string(args, name)
    if value is None:
        return None
    return parse_post_id(value)


def _exclude(args: dict[str, Any]) -> str | None:
    value = args.get("exclude")
    if value is None:
        return None
    if not isinstance(value, list) or not all(item in {"replies", "reposts"} for item in value):
        raise ConnectorExecutionError("invalid_input", "exclude must contain replies and/or reposts.")
    return ",".join(dict.fromkeys(value))


def _api_search_params(filters: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in filters.items()
        if value is not None and key not in {"limit", "query"}
    }


def _api_timeline_params(filters: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in filters.items() if value is not None and key != "limit"}


def _field_bound(args: dict[str, Any]) -> dict[str, tuple[str, ...]]:
    return {
        "post_fields": tuple(sorted(_fields(args, "post_fields", POST_FIELDS, DEFAULT_POST_FIELDS))),
        "expansions": tuple(sorted(_fields(args, "expansions", EXPANSIONS, DEFAULT_EXPANSIONS))),
        "user_fields": tuple(sorted(_fields(args, "user_fields", USER_FIELDS, DEFAULT_USER_FIELDS))),
        "media_fields": tuple(sorted(_fields(args, "media_fields", MEDIA_FIELDS, DEFAULT_MEDIA_FIELDS))),
    }


def _post_params(args: dict[str, Any], *, require_conversation: bool = False) -> dict[str, Any]:
    fields = set(_fields(args, "post_fields", POST_FIELDS, DEFAULT_POST_FIELDS))
    if require_conversation:
        fields.add("conversation_id")
    expansions = set(_fields(args, "expansions", EXPANSIONS, DEFAULT_EXPANSIONS))
    return {
        "tweet.fields": ",".join(sorted(fields)),
        "expansions": ",".join(sorted(expansions)),
        "user.fields": ",".join(sorted(_fields(args, "user_fields", USER_FIELDS, DEFAULT_USER_FIELDS))),
        "media.fields": ",".join(sorted(_fields(args, "media_fields", MEDIA_FIELDS, DEFAULT_MEDIA_FIELDS))),
    }


def _user_params() -> dict[str, Any]:
    return {"user.fields": ",".join(sorted(DEFAULT_USER_FIELDS))}


def _list_params() -> dict[str, Any]:
    return {
        "list.fields": ",".join(sorted(DEFAULT_LIST_FIELDS)),
        "expansions": "owner_id",
        "user.fields": ",".join(sorted(DEFAULT_USER_FIELDS)),
    }


def _fields(
    args: dict[str, Any], name: str, allowed: set[str], defaults: set[str]
) -> set[str]:
    value = args.get(name)
    if value is None:
        return set(defaults)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConnectorExecutionError("invalid_input", f"{name} must be an array of strings.")
    requested = set(value)
    invalid = sorted(requested - allowed)
    if invalid:
        raise ConnectorExecutionError(
            "invalid_input", f"Unsupported {name}: {', '.join(invalid)}."
        )
    return defaults | requested


def _required_cursor(value: Any) -> str:
    if not isinstance(value, str) or not value:
        raise ConnectorExecutionError("invalid_input", "cursor must be a non-empty string.")
    return value


def _cursor_token(args: dict[str, Any], tool: str, bound: dict[str, Any]) -> str | None:
    cursor = args.get("cursor")
    if cursor is None:
        return None
    return decode_cursor(_required_cursor(cursor), tool, bound)["token"]


def _next_cursor(payload: dict[str, Any], tool: str, bound: dict[str, Any]) -> str | None:
    token = _meta(payload).get("next_token")
    return encode_cursor(tool, token, bound) if isinstance(token, str) else None


def _state_string(state: dict[str, Any], name: str) -> str:
    value = state.get(name)
    if not isinstance(value, str):
        raise ConnectorExecutionError("invalid_input", "Invalid X pagination cursor.")
    return value


def _cost_ceiling(args: dict[str, Any], default: Decimal | None) -> Decimal | None:
    value = args.get("max_cost_usd")
    if value is None:
        return default
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError("invalid_input", "max_cost_usd must be a decimal string.")
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ConnectorExecutionError("invalid_input", "max_cost_usd must be a decimal string.") from exc
    if parsed < 0:
        raise ConnectorExecutionError("invalid_input", "max_cost_usd must not be negative.")
    return parsed


def _reply_edges(posts: list[dict[str, Any]]) -> list[dict[str, str]]:
    edges: list[dict[str, str]] = []
    for post in posts:
        for ref in post.get("referenced_posts") or []:
            if isinstance(ref, dict) and ref.get("type") == "replied_to" and isinstance(ref.get("id"), str):
                edges.append({"post_id": post["id"], "parent_id": ref["id"]})
    return edges


def _append_rate_limit(items: list[dict[str, Any]], rate: dict[str, str]) -> None:
    if rate and items:
        items[0]["rate_limit"] = rate
