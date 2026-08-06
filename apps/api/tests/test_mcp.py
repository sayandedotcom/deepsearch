import pytest
from fastapi import Response
from opencontext_api.main import mcp, ready


@pytest.mark.anyio
async def test_mcp_lists_all_public_youtube_tools() -> None:
    payload = await mcp(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    )
    tools = payload["result"]["tools"]
    assert {tool["name"] for tool in tools} == {
        "youtube_search_videos",
        "youtube_search_channels",
        "youtube_get_video",
        "youtube_get_videos",
        "youtube_get_channel",
        "youtube_list_channel_videos",
        "youtube_get_comments",
        "youtube_get_comment_replies",
    }
    assert all(tool["inputSchema"]["type"] == "object" for tool in tools)


def test_readiness_reports_missing_youtube_key(monkeypatch) -> None:
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    response = Response()
    payload = ready(response)
    assert response.status_code == 503
    assert payload["connectors"]["youtube"]["code"] == "credential_missing"
