from collections.abc import Callable

import httpx
import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.reddit.client import RedditClient
from opencontext_connectors.reddit.config import RedditConfig
from opencontext_connectors.reddit.connector import RedditConnector


def config(**overrides: object) -> RedditConfig:
    values: dict[str, object] = {
        "client_id": "client-id",
        "client_secret": "client-secret",
        "user_agent": "linux:opencontext:test (by /u/opencontext)",
        "access_approved": True,
        "api_base_url": "https://oauth.reddit.test",
        "token_url": "https://www.reddit.test/api/v1/access_token",
        "max_retries": 0,
    }
    values.update(overrides)
    return RedditConfig(**values)  # type: ignore[arg-type]


def token_response() -> httpx.Response:
    return httpx.Response(
        200, json={"access_token": "test-token", "token_type": "bearer", "expires_in": 3600}
    )


def post_thing(post_id: str, *, over_18: bool = False) -> dict[str, object]:
    return {
        "kind": "t3",
        "data": {
            "id": post_id,
            "name": f"t3_{post_id}",
            "permalink": f"/r/python/comments/{post_id}/example/",
            "title": f"Post {post_id}",
            "selftext": "body",
            "author": "author",
            "subreddit": "python",
            "created_utc": 1_700_000_000,
            "score": 12,
            "num_comments": 2,
            "over_18": over_18,
        },
    }


def mock_connector(
    handler: Callable[[httpx.Request], httpx.Response], **config_overrides: object
) -> tuple[RedditConnector, httpx.AsyncClient]:
    reddit_config = config(**config_overrides)
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return (
        RedditConnector(reddit_config, RedditClient(reddit_config, http_client)),
        http_client,
    )


@pytest.mark.anyio
async def test_search_posts_uses_oauth_normalizes_and_reports_rate_limit() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "www.reddit.test":
            return token_response()
        return httpx.Response(
            200,
            headers={
                "X-Ratelimit-Used": "1",
                "X-Ratelimit-Remaining": "99",
                "X-Ratelimit-Reset": "60",
            },
            json={
                "kind": "Listing",
                "data": {"after": "t3_next", "children": [post_thing("abc123")]},
            },
        )

    connector, http_client = mock_connector(handler)
    result = await connector.execute(
        "reddit_search_posts", {"query": "opencontext", "subreddit": "python", "limit": 25}
    )
    await http_client.aclose()

    assert result.items[0]["id"] == "abc123"
    assert result.items[0]["url"].startswith("https://www.reddit.com/")
    assert result.has_more is True
    assert result.usage.requests == 2
    assert result.usage.rate_limits[0].remaining == 99
    assert seen[0].headers["user-agent"] == "linux:opencontext:test (by /u/opencontext)"
    assert seen[0].headers["authorization"].startswith("Basic ")
    assert seen[1].headers["authorization"] == "Bearer test-token"
    assert seen[1].url.path == "/r/python/search"
    assert seen[1].url.params["type"] == "link"


@pytest.mark.anyio
async def test_get_posts_preserves_order_and_reports_missing_and_filtered() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "www.reddit.test":
            return token_response()
        return httpx.Response(
            200,
            json={
                "kind": "Listing",
                "data": {
                    "children": [
                        post_thing("two"),
                        post_thing("one"),
                        post_thing("adult", over_18=True),
                    ]
                },
            },
        )

    connector, http_client = mock_connector(handler)
    result = await connector.execute(
        "reddit_get_posts", {"post_refs": ["one", "missing", "two", "adult"]}
    )
    await http_client.aclose()

    assert [item["id"] for item in result.items] == ["one", "two"]
    assert result.missing_ids == ["missing"]
    assert result.warnings[0].code == "content_filtered"


@pytest.mark.anyio
async def test_comment_tree_emits_continuation_and_expands_it() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "www.reddit.test":
            return token_response()
        calls.append(request.url.path)
        if request.url.path == "/comments/abc123":
            comment = {
                "kind": "t1",
                "data": {
                    "id": "first",
                    "name": "t1_first",
                    "link_id": "t3_abc123",
                    "parent_id": "t3_abc123",
                    "body": "first comment",
                    "author": "commenter",
                    "permalink": "/r/python/comments/abc123/example/first/",
                    "replies": {
                        "kind": "Listing",
                        "data": {
                            "children": [
                                {
                                    "kind": "more",
                                    "data": {
                                        "children": ["second"],
                                        "parent_id": "t1_first",
                                        "count": 1,
                                    },
                                }
                            ]
                        },
                    },
                },
            }
            return httpx.Response(
                200,
                json=[
                    {"kind": "Listing", "data": {"children": [post_thing("abc123")]}},
                    {"kind": "Listing", "data": {"children": [comment]}},
                ],
            )
        assert request.url.params["children"] == "second"
        return httpx.Response(
            200,
            json={
                "json": {
                    "data": {
                        "things": [
                            {
                                "kind": "t1",
                                "data": {
                                    "id": "second",
                                    "name": "t1_second",
                                    "link_id": "t3_abc123",
                                    "parent_id": "t1_first",
                                    "body": "second comment",
                                    "author": "other",
                                },
                            }
                        ]
                    }
                }
            },
        )

    connector, http_client = mock_connector(handler)
    tree = await connector.execute("reddit_get_post_comments", {"post_ref": "abc123"})
    cursor = tree.items[0]["continuations"][0]["cursor"]
    more = await connector.execute("reddit_get_more_comments", {"cursor": cursor})
    await http_client.aclose()

    assert tree.items[0]["complete"] is False
    assert tree.items[0]["comments"][0]["id"] == "first"
    assert more.items[0]["comments"][0]["id"] == "second"
    assert calls == ["/comments/abc123", "/api/morechildren"]


@pytest.mark.anyio
async def test_comment_search_is_explicitly_unavailable() -> None:
    connector, http_client = mock_connector(lambda request: token_response())

    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute("reddit_search_comments", {"query": "opencontext"})
    await http_client.aclose()

    assert exc.value.code == "capability_unavailable"


@pytest.mark.anyio
async def test_client_refreshes_once_after_unauthorized() -> None:
    token_number = 0
    data_number = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_number, data_number
        if request.url.host == "www.reddit.test":
            token_number += 1
            return httpx.Response(
                200,
                json={
                    "access_token": f"token-{token_number}",
                    "token_type": "bearer",
                    "expires_in": 3600,
                },
            )
        data_number += 1
        if data_number == 1:
            assert request.headers["authorization"] == "Bearer token-1"
            return httpx.Response(401, json={"message": "Unauthorized"})
        assert request.headers["authorization"] == "Bearer token-2"
        return httpx.Response(
            200,
            json={"kind": "Listing", "data": {"children": [post_thing("abc123")]}},
        )

    connector, http_client = mock_connector(handler)
    result = await connector.execute("reddit_get_post", {"post_ref": "abc123"})
    await http_client.aclose()

    assert result.items[0]["id"] == "abc123"
    assert token_number == 2
    assert data_number == 2
    assert result.usage.requests == 4


@pytest.mark.anyio
async def test_user_history_requires_capability() -> None:
    connector, http_client = mock_connector(lambda request: token_response())

    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute("reddit_list_user_posts", {"user_ref": "opencontext"})
    await http_client.aclose()

    assert exc.value.code == "capability_unavailable"


def test_config_requires_approved_access() -> None:
    with pytest.raises(ConnectorExecutionError) as exc:
        config(access_approved=False).validate()

    assert exc.value.code == "access_not_approved"
