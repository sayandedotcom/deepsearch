import httpx
import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.x.client import XClient
from opencontext_connectors.x.config import XConfig
from opencontext_connectors.x.connector import XConnector


@pytest.mark.anyio
async def test_search_recent_posts_normalizes_results_and_reports_cost() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            headers={"x-rate-limit-remaining": "14"},
            json={
                "data": [
                    {
                        "id": "123",
                        "text": "hello",
                        "author_id": "42",
                        "conversation_id": "123",
                        "public_metrics": {"like_count": 2},
                    }
                ],
                "includes": {"users": [{"id": "42", "username": "opencontext", "name": "OC"}]},
                "meta": {"next_token": "next"},
            },
        )

    config = XConfig(
        bearer_token="test-token",
        api_base_url="https://example.test/2",
        default_max_cost_usd=None,
    )
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    connector = XConnector(config, XClient(config, http_client))
    result = await connector.execute(
        "x_search_recent_posts",
        {"query": "opencontext", "limit": 10, "max_cost_usd": "0.10"},
    )
    await http_client.aclose()

    assert result.items[0]["id"] == "123"
    assert result.items[0]["author"]["username"] == "opencontext"
    assert result.items[0]["rate_limit"]["x-rate-limit-remaining"] == "14"
    assert result.has_more is True
    assert [(entry.bucket, entry.units) for entry in result.usage.quota] == [
        ("x_post_reads", 1),
        ("estimated_cost_micros_usd", 5000),
    ]
    assert seen[0].url.path == "/2/tweets/search/recent"
    assert seen[0].headers["authorization"] == "Bearer test-token"
    assert seen[0].url.params["query"] == "opencontext"
    assert seen[0].url.params["max_results"] == "10"


@pytest.mark.anyio
async def test_get_posts_preserves_order_and_missing_ids() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": "2", "text": "second"},
                    {"id": "1", "text": "first"},
                ]
            },
        )

    config = XConfig(bearer_token="test-token", default_max_cost_usd=None)
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    connector = XConnector(config, XClient(config, http_client))
    result = await connector.execute(
        "x_get_posts",
        {"post_refs": ["1", "3", "2"], "max_cost_usd": "0.05"},
    )
    await http_client.aclose()

    assert [item["id"] for item in result.items] == ["1", "2"]
    assert result.missing_ids == ["3"]


@pytest.mark.anyio
async def test_cost_limit_blocks_before_dispatch() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"data": []})

    config = XConfig(bearer_token="test-token", default_max_cost_usd=None)
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    connector = XConnector(config, XClient(config, http_client))

    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute(
            "x_search_recent_posts",
            {"query": "opencontext", "limit": 10, "max_cost_usd": "0.01"},
        )
    await http_client.aclose()

    assert exc.value.code == "cost_limit_exceeded"
    assert called is False


@pytest.mark.anyio
async def test_full_archive_tool_requires_access_mode() -> None:
    config = XConfig(bearer_token="test-token", default_max_cost_usd=None)
    http_client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={}))
    )
    connector = XConnector(config, XClient(config, http_client))

    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute(
            "x_search_all_posts",
            {"query": "opencontext", "limit": 10, "max_cost_usd": "1.00"},
        )
    await connector.close()

    assert exc.value.code == "permission_denied"
