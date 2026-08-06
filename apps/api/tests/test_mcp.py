import pytest
from fastapi import Response
from opencontext_api.main import mcp, ready


@pytest.mark.anyio
async def test_mcp_lists_all_public_tools() -> None:
    payload = await mcp({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    tools = payload["result"]["tools"]
    names = {tool["name"] for tool in tools}
    assert {
        "youtube_search_videos",
        "youtube_search_channels",
        "youtube_get_video",
        "youtube_get_videos",
        "youtube_get_channel",
        "youtube_list_channel_videos",
        "youtube_get_comments",
        "youtube_get_comment_replies",
    }.issubset(names)
    assert {
        "x_search_recent_posts",
        "x_get_post",
        "x_get_posts",
        "x_get_conversation",
        "x_get_user",
        "x_get_user_posts",
        "x_get_user_mentions",
        "x_get_list",
        "x_get_list_posts",
        "x_get_list_members",
    }.issubset(names)
    assert {
        "reddit_search_posts",
        "reddit_get_post",
        "reddit_get_posts",
        "reddit_get_comment",
        "reddit_get_post_comments",
        "reddit_get_more_comments",
        "reddit_search_communities",
        "reddit_get_community",
        "reddit_list_community_posts",
        "reddit_get_user",
    }.issubset(names)
    assert "reddit_search_comments" not in names
    assert not any(name.startswith("linkedin_") for name in names)
    assert all(tool["inputSchema"]["type"] == "object" for tool in tools)


def test_readiness_reports_missing_youtube_key(monkeypatch) -> None:
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    response = Response()
    payload = ready(response)
    assert response.status_code == 503
    assert payload["connectors"]["youtube"]["code"] == "credential_missing"


@pytest.mark.anyio
async def test_mcp_routes_x_tool_errors() -> None:
    payload = await mcp(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "x_get_post",
                "arguments": {"post_ref": "123", "max_cost_usd": "1.00"},
            },
        }
    )

    result = payload["result"]
    assert result["isError"] is True
    assert result["structuredContent"]["error"]["code"] == "credential_missing"


@pytest.mark.anyio
async def test_mcp_routes_reddit_tool_errors() -> None:
    payload = await mcp(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "reddit_get_post", "arguments": {"post_ref": "abc123"}},
        }
    )

    result = payload["result"]
    assert result["isError"] is True
    assert result["structuredContent"]["error"]["code"] == "credential_missing"
