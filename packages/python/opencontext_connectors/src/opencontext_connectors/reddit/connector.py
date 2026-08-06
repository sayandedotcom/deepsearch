from collections.abc import Awaitable, Callable
from typing import Any

from opencontext_connector_sdk import (
    Connector,
    ConnectorExecutionError,
    ConnectorProvenance,
    ConnectorResult,
    ConnectorWarning,
    ToolContext,
)

from opencontext_connectors.reddit.client import RedditClient, RedditResponse
from opencontext_connectors.reddit.config import RedditConfig
from opencontext_connectors.reddit.cursors import (
    decode_comment_cursor,
    decode_listing_cursor,
    encode_listing_cursor,
)
from opencontext_connectors.reddit.identifiers import (
    parse_comment_id,
    parse_post_id,
    parse_subreddit,
    parse_username,
)
from opencontext_connectors.reddit.manifest import manifest
from opencontext_connectors.reddit.normalizers import (
    listing_after,
    listing_children,
    normalize_comment_thing,
    normalize_comment_tree,
    normalize_community_thing,
    normalize_more_children,
    normalize_post_thing,
    normalize_user_thing,
)
from opencontext_connectors.reddit.quota import usage_for

POST_SEARCH_SORTS = {"relevance", "hot", "top", "new", "comments"}
TIME_FILTERS = {"hour", "day", "week", "month", "year", "all"}
COMMENT_SORTS = {"confidence", "top", "new", "controversial", "old", "qa", "live"}
COMMUNITY_SORTS = {"hot", "new", "top", "controversial", "rising"}
USER_SORTS = {"hot", "new", "top", "controversial"}


class RedditConnector(Connector):
    def __init__(
        self, config: RedditConfig | None = None, client: RedditClient | None = None
    ) -> None:
        self.config = config or RedditConfig.from_env()
        self.client = client or RedditClient(self.config)

    def manifest(self):  # type intentionally inferred for SDK compatibility
        return manifest(
            self.config.access_mode, enable_user_history=self.config.enable_user_history
        )

    async def close(self) -> None:
        await self.client.close()

    async def execute(
        self, tool: str, arguments: dict[str, Any], context: ToolContext | None = None
    ) -> ConnectorResult:
        handlers: dict[str, Callable[[dict[str, Any]], Awaitable[ConnectorResult]]] = {
            "reddit_search_posts": self._search_posts,
            "reddit_get_post": self._get_post,
            "reddit_get_posts": self._get_posts,
            "reddit_get_comment": self._get_comment,
            "reddit_get_post_comments": self._get_post_comments,
            "reddit_get_more_comments": self._get_more_comments,
            "reddit_search_communities": self._search_communities,
            "reddit_get_community": self._get_community,
            "reddit_list_community_posts": self._list_community_posts,
            "reddit_get_user": self._get_user,
            "reddit_list_user_posts": self._list_user_posts,
            "reddit_list_user_comments": self._list_user_comments,
        }
        if tool == "reddit_search_comments":
            raise ConnectorExecutionError(
                "capability_unavailable",
                "Reddit's documented Data API does not provide public comment search.",
            )
        handler = handlers.get(tool)
        if handler is None:
            raise ConnectorExecutionError("invalid_input", f"Unknown Reddit tool: {tool}.")
        if not isinstance(arguments, dict):
            raise ConnectorExecutionError("invalid_input", "Tool arguments must be an object.")
        return await handler(arguments)

    def _result(
        self,
        tool: str,
        items: list[dict[str, Any]],
        response: RedditResponse,
        *,
        next_cursor: str | None = None,
        missing_ids: list[str] | None = None,
        warnings: list[ConnectorWarning] | None = None,
    ) -> ConnectorResult:
        return ConnectorResult(
            connector="reddit",
            tool=tool,
            items=items,
            next_cursor=next_cursor,
            has_more=next_cursor is not None,
            missing_ids=missing_ids or [],
            warnings=warnings or [],
            provenance=ConnectorProvenance(
                provider="reddit_data_api", access_mode=self.config.access_mode
            ),
            usage=usage_for(
                data_requests=response.data_requests,
                oauth_requests=response.oauth_requests,
                rate_limit=response.rate_limit,
            ),
        )

    async def _search_posts(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "reddit_search_posts"
        query = _string(args, "query", max_length=512)
        subreddit_value = _optional_string(args, "subreddit")
        subreddit = parse_subreddit(subreddit_value) if subreddit_value else None
        limit = _limit(args, 25)
        sort = _enum(args, "sort", POST_SEARCH_SORTS, "relevance")
        time_filter = _enum(args, "time", TIME_FILTERS, "all")
        include_over_18 = _boolean(args, "include_over_18", False)
        filters = {
            "query": query,
            "subreddit": subreddit.lower() if subreddit else None,
            "limit": limit,
            "sort": sort,
            "time": time_filter,
            "include_over_18": include_over_18,
        }
        after = _listing_cursor(args, tool, filters)
        path = f"r/{subreddit}/search" if subreddit else "search"
        response = await self.client.get(
            path,
            operation=tool,
            q=query,
            restrict_sr="true" if subreddit else None,
            type="link",
            sort=sort,
            t=time_filter,
            limit=limit,
            after=after,
            raw_json=1,
        )
        posts = [normalize_post_thing(thing) for thing in listing_children(response.payload)]
        items, warnings = _filter_over_18(posts, include_over_18)
        next_cursor = _next_listing_cursor(response.payload, tool, filters)
        return self._result(tool, items, response, next_cursor=next_cursor, warnings=warnings)

    async def _get_post(self, args: dict[str, Any]) -> ConnectorResult:
        post_id = parse_post_id(_string(args, "post_ref", fallback="post_id"))
        include_over_18 = _boolean(args, "include_over_18", False)
        response = await self.client.get(
            "api/info", operation="reddit_get_post", id=f"t3_{post_id}", raw_json=1
        )
        children = listing_children(response.payload)
        if not children:
            raise ConnectorExecutionError("not_found", "Reddit post was not found.")
        item = normalize_post_thing(children[0])
        _require_content_allowed(item, include_over_18)
        return self._result("reddit_get_post", [item], response)

    async def _get_posts(self, args: dict[str, Any]) -> ConnectorResult:
        refs = args.get("post_refs", args.get("post_ids"))
        if not isinstance(refs, list) or not refs or not all(isinstance(ref, str) for ref in refs):
            raise ConnectorExecutionError("invalid_input", "post_refs must be a non-empty array.")
        ids = list(dict.fromkeys(parse_post_id(ref) for ref in refs))
        if len(ids) > 100:
            raise ConnectorExecutionError("invalid_input", "At most 100 unique posts are allowed.")
        include_over_18 = _boolean(args, "include_over_18", False)
        response = await self.client.get(
            "api/info",
            operation="reddit_get_posts",
            id=",".join(f"t3_{post_id}" for post_id in ids),
            raw_json=1,
        )
        normalized = [normalize_post_thing(thing) for thing in listing_children(response.payload)]
        by_id = {item["id"]: item for item in normalized}
        items: list[dict[str, Any]] = []
        missing: list[str] = []
        filtered: list[str] = []
        for post_id in ids:
            item = by_id.get(post_id)
            if item is None:
                missing.append(post_id)
            elif item.get("over_18") is True and not include_over_18:
                filtered.append(post_id)
            else:
                items.append(item)
        warnings = (
            [
                ConnectorWarning(
                    "content_filtered",
                    f"Filtered {len(filtered)} over-18 Reddit post(s) from this result.",
                )
            ]
            if filtered
            else []
        )
        return self._result(
            "reddit_get_posts",
            items,
            response,
            missing_ids=missing,
            warnings=warnings,
        )

    async def _get_comment(self, args: dict[str, Any]) -> ConnectorResult:
        comment_id = parse_comment_id(_string(args, "comment_ref", fallback="comment_id"))
        response = await self.client.get(
            "api/info", operation="reddit_get_comment", id=f"t1_{comment_id}", raw_json=1
        )
        children = listing_children(response.payload)
        if not children:
            raise ConnectorExecutionError("not_found", "Reddit comment was not found.")
        return self._result("reddit_get_comment", [normalize_comment_thing(children[0])], response)

    async def _get_post_comments(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "reddit_get_post_comments"
        post_id = parse_post_id(_string(args, "post_ref"))
        limit = _limit(args, 100)
        sort = _enum(args, "sort", COMMENT_SORTS, "confidence")
        depth = _optional_integer(args, "depth", minimum=1, maximum=100)
        focus = _optional_string(args, "focus_comment")
        focus_id = parse_comment_id(focus) if focus else None
        context = _integer(args, "context", 0, minimum=0, maximum=8)
        if context and not focus_id:
            raise ConnectorExecutionError("invalid_input", "context requires focus_comment.")
        include_over_18 = _boolean(args, "include_over_18", False)
        link_id = f"t3_{post_id}"
        response = await self.client.get(
            f"comments/{post_id}",
            operation=tool,
            limit=limit,
            sort=sort,
            depth=depth,
            comment=focus_id,
            context=context if focus_id else None,
            showmore="true",
            raw_json=1,
        )
        post, comments, continuations = normalize_comment_tree(
            response.payload,
            link_id=link_id,
            sort=sort,
            depth=depth,
            include_over_18=include_over_18,
        )
        _require_content_allowed(post, include_over_18)
        edges = [
            {"comment_fullname": comment["fullname"], "parent_fullname": comment["parent_fullname"]}
            for comment in comments
        ]
        item = {
            "post": post,
            "comments": comments,
            "parent_edges": edges,
            "continuations": continuations,
            "sort": sort,
            "focus_comment_id": focus_id,
            "complete": not continuations,
            "completeness_reasons": ["unresolved_more_branches"] if continuations else [],
        }
        warnings = (
            [
                ConnectorWarning(
                    "comment_tree_incomplete",
                    "The Reddit comment tree contains provider continuation branches.",
                )
            ]
            if continuations
            else []
        )
        return self._result(tool, [item], response, warnings=warnings)

    async def _get_more_comments(self, args: dict[str, Any]) -> ConnectorResult:
        cursor = _string(args, "cursor")
        state = decode_comment_cursor(cursor)
        response = await self.client.get(
            "api/morechildren",
            operation="reddit_get_more_comments",
            api_type="json",
            link_id=state["link_id"],
            children=",".join(state["children"]),
            sort=state["sort"],
            depth=state["depth"],
            limit_children="true",
            raw_json=1,
        )
        comments, continuations = normalize_more_children(
            response.payload,
            link_id=state["link_id"],
            sort=state["sort"],
            depth=state["depth"],
            include_over_18=state["include_over_18"],
        )
        item = {
            "post_fullname": state["link_id"],
            "comments": comments,
            "parent_edges": [
                {
                    "comment_fullname": comment["fullname"],
                    "parent_fullname": comment["parent_fullname"],
                }
                for comment in comments
            ],
            "continuations": continuations,
            "complete": not continuations,
        }
        return self._result("reddit_get_more_comments", [item], response)

    async def _search_communities(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "reddit_search_communities"
        query = _string(args, "query", max_length=512)
        limit = _limit(args, 25)
        sort = _enum(args, "sort", {"relevance", "activity"}, "relevance")
        include_over_18 = _boolean(args, "include_over_18", False)
        filters = {
            "query": query,
            "limit": limit,
            "sort": sort,
            "include_over_18": include_over_18,
        }
        response = await self.client.get(
            "subreddits/search",
            operation=tool,
            q=query,
            sort=sort,
            limit=limit,
            after=_listing_cursor(args, tool, filters),
            show_users="false",
            raw_json=1,
        )
        communities = [
            normalize_community_thing(thing) for thing in listing_children(response.payload)
        ]
        items, warnings = _filter_over_18(communities, include_over_18)
        return self._result(
            tool,
            items,
            response,
            next_cursor=_next_listing_cursor(response.payload, tool, filters),
            warnings=warnings,
        )

    async def _get_community(self, args: dict[str, Any]) -> ConnectorResult:
        subreddit = parse_subreddit(_string(args, "subreddit"))
        response = await self.client.get(
            f"r/{subreddit}/about", operation="reddit_get_community", raw_json=1
        )
        if not isinstance(response.payload, dict) or response.payload.get("kind") != "t5":
            raise ConnectorExecutionError("not_found", "Reddit community was not found.")
        return self._result(
            "reddit_get_community", [normalize_community_thing(response.payload)], response
        )

    async def _list_community_posts(self, args: dict[str, Any]) -> ConnectorResult:
        tool = "reddit_list_community_posts"
        subreddit = parse_subreddit(_string(args, "subreddit"))
        sort = _enum(args, "sort", COMMUNITY_SORTS, "hot")
        time_filter = _enum(args, "time", TIME_FILTERS, "all")
        if sort not in {"top", "controversial"} and "time" in args and time_filter != "all":
            raise ConnectorExecutionError(
                "invalid_input", "time is supported only for top and controversial listings."
            )
        limit = _limit(args, 25)
        include_over_18 = _boolean(args, "include_over_18", False)
        filters = {
            "subreddit": subreddit.lower(),
            "sort": sort,
            "time": time_filter,
            "limit": limit,
            "include_over_18": include_over_18,
        }
        response = await self.client.get(
            f"r/{subreddit}/{sort}",
            operation=tool,
            t=time_filter if sort in {"top", "controversial"} else None,
            limit=limit,
            after=_listing_cursor(args, tool, filters),
            raw_json=1,
        )
        posts = [normalize_post_thing(thing) for thing in listing_children(response.payload)]
        items, warnings = _filter_over_18(posts, include_over_18)
        return self._result(
            tool,
            items,
            response,
            next_cursor=_next_listing_cursor(response.payload, tool, filters),
            warnings=warnings,
        )

    async def _get_user(self, args: dict[str, Any]) -> ConnectorResult:
        username = parse_username(_string(args, "user_ref", fallback="username"))
        response = await self.client.get(
            f"user/{username}/about", operation="reddit_get_user", raw_json=1
        )
        if not isinstance(response.payload, dict) or response.payload.get("kind") != "t2":
            raise ConnectorExecutionError("not_found", "Reddit user was not found.")
        return self._result("reddit_get_user", [normalize_user_thing(response.payload)], response)

    async def _list_user_posts(self, args: dict[str, Any]) -> ConnectorResult:
        return await self._list_user_history("reddit_list_user_posts", "submitted", args, "t3")

    async def _list_user_comments(self, args: dict[str, Any]) -> ConnectorResult:
        return await self._list_user_history("reddit_list_user_comments", "comments", args, "t1")

    async def _list_user_history(
        self, tool: str, endpoint: str, args: dict[str, Any], kind: str
    ) -> ConnectorResult:
        if not self.config.enable_user_history:
            raise ConnectorExecutionError(
                "capability_unavailable",
                "Public Reddit user history is not enabled for this deployment.",
            )
        username = parse_username(_string(args, "user_ref", fallback="username"))
        sort = _enum(args, "sort", USER_SORTS, "new")
        time_value = args.get("time")
        time_filter = None if time_value is None else _enum(args, "time", TIME_FILTERS, "all")
        limit = _limit(args, 25)
        include_over_18 = _boolean(args, "include_over_18", False)
        filters = {
            "username": username.lower(),
            "sort": sort,
            "time": time_filter,
            "limit": limit,
            "include_over_18": include_over_18,
        }
        response = await self.client.get(
            f"user/{username}/{endpoint}",
            operation=tool,
            sort=sort,
            t=time_filter,
            limit=limit,
            after=_listing_cursor(args, tool, filters),
            raw_json=1,
        )
        children = listing_children(response.payload)
        if kind == "t3":
            values = [
                normalize_post_thing(thing) for thing in children if thing.get("kind") == kind
            ]
            items, warnings = _filter_over_18(values, include_over_18)
        else:
            items = [
                normalize_comment_thing(thing) for thing in children if thing.get("kind") == kind
            ]
            warnings = []
        warnings.append(
            ConnectorWarning(
                "history_window_limited",
                "Reddit user listings are bounded current views, not complete account history.",
            )
        )
        return self._result(
            tool,
            items,
            response,
            next_cursor=_next_listing_cursor(response.payload, tool, filters),
            warnings=warnings,
        )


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


def _limit(args: dict[str, Any], default: int) -> int:
    return _integer(args, "limit", default, minimum=1, maximum=100)


def _integer(args: dict[str, Any], name: str, default: int, *, minimum: int, maximum: int) -> int:
    value = args.get(name, default)
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ConnectorExecutionError(
            "invalid_input", f"{name} must be between {minimum} and {maximum}."
        )
    return value


def _optional_integer(args: dict[str, Any], name: str, *, minimum: int, maximum: int) -> int | None:
    if args.get(name) is None:
        return None
    return _integer(args, name, minimum, minimum=minimum, maximum=maximum)


def _enum(args: dict[str, Any], name: str, allowed: set[str], default: str) -> str:
    value = args.get(name, default)
    if not isinstance(value, str) or value not in allowed:
        raise ConnectorExecutionError("invalid_input", f"Invalid {name} value.")
    return value


def _boolean(args: dict[str, Any], name: str, default: bool) -> bool:
    value = args.get(name, default)
    if not isinstance(value, bool):
        raise ConnectorExecutionError("invalid_input", f"{name} must be a boolean.")
    return value


def _listing_cursor(args: dict[str, Any], tool: str, filters: dict[str, Any]) -> str | None:
    cursor = args.get("cursor")
    if cursor is None:
        return None
    if not isinstance(cursor, str) or not cursor:
        raise ConnectorExecutionError("invalid_input", "cursor must be a non-empty string.")
    return decode_listing_cursor(cursor, tool, filters)


def _next_listing_cursor(payload: Any, tool: str, filters: dict[str, Any]) -> str | None:
    after = listing_after(payload)
    return encode_listing_cursor(tool, after, filters) if after else None


def _filter_over_18(
    items: list[dict[str, Any]], include_over_18: bool
) -> tuple[list[dict[str, Any]], list[ConnectorWarning]]:
    if include_over_18:
        return items, []
    filtered = [item for item in items if item.get("over_18") is True]
    kept = [item for item in items if item.get("over_18") is not True]
    warnings = (
        [
            ConnectorWarning(
                "content_filtered",
                f"Filtered {len(filtered)} over-18 Reddit item(s) from this result.",
            )
        ]
        if filtered
        else []
    )
    return kept, warnings


def _require_content_allowed(item: dict[str, Any], include_over_18: bool) -> None:
    if item.get("over_18") is True and not include_over_18:
        raise ConnectorExecutionError(
            "permission_denied",
            "This Reddit resource requires include_over_18=true and provider access.",
        )
