import httpx
import pytest
from opencontext_connectors.youtube.client import YouTubeClient
from opencontext_connectors.youtube.config import YouTubeConfig
from opencontext_connectors.youtube.connector import YouTubeConnector


@pytest.mark.anyio
async def test_search_enriches_results_and_reports_usage() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("/search"):
            return httpx.Response(
                200,
                json={
                    "items": [{"id": {"videoId": "dQw4w9WgXcQ"}}],
                    "nextPageToken": "page-2",
                },
            )
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": "dQw4w9WgXcQ",
                        "etag": "etag",
                        "snippet": {
                            "title": "Example",
                            "description": "Provider text",
                            "channelId": "UC_x5XG1OV2P6uZZ5FSM9Ttw",
                        },
                        "contentDetails": {"duration": "PT1M2S", "caption": "true"},
                        "statistics": {"viewCount": "9007199254740993"},
                    }
                ]
            },
        )

    config = YouTubeConfig(api_key="test-key", api_base_url="https://example.test/youtube/v3")
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    connector = YouTubeConnector(config, YouTubeClient(config, http_client))
    result = await connector.execute("youtube_search_videos", {"query": "example"})
    await http_client.aclose()

    assert result.items[0]["duration_seconds"] == 62
    assert result.items[0]["view_count"] == 9007199254740993
    assert result.has_more is True
    assert result.usage.requests == 2
    assert [(entry.bucket, entry.units) for entry in result.usage.quota] == [
        ("search_queries", 1),
        ("general", 1),
    ]
    assert all(request.url.params["key"] == "test-key" for request in seen)
    assert seen[0].url.params["type"] == "video"


@pytest.mark.anyio
async def test_get_videos_preserves_order_and_missing_ids() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "items": [
                    {"id": "M7lc1UVf-VE", "snippet": {"title": "Second"}},
                    {"id": "dQw4w9WgXcQ", "snippet": {"title": "First"}},
                ]
            },
        )

    config = YouTubeConfig(api_key="test-key")
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    connector = YouTubeConnector(config, YouTubeClient(config, http_client))
    result = await connector.execute(
        "youtube_get_videos",
        {"video_refs": ["dQw4w9WgXcQ", "aaaaaaaaaaa", "M7lc1UVf-VE"]},
    )
    await http_client.aclose()

    assert [item["id"] for item in result.items] == ["dQw4w9WgXcQ", "M7lc1UVf-VE"]
    assert result.missing_ids == ["aaaaaaaaaaa"]
