import pytest
from fastapi import Response
from opencontext_api.main import app, mcp, ready
from opencontext_connector_sdk import ConnectorProvenance, ConnectorResult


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


@pytest.mark.anyio
async def test_mcp_lists_linkedin_only_when_explicitly_enabled(monkeypatch) -> None:
    monkeypatch.setenv("LINKEDIN_ENABLED", "true")
    monkeypatch.setenv("LINKEDIN_REMOTE_MCP_DISPLAY_APPROVED", "true")

    payload = await mcp({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = {tool["name"] for tool in payload["result"]["tools"]}

    assert "linkedin_get_me" in names
    assert "linkedin_search_professional_profiles" not in names


@pytest.mark.anyio
async def test_mcp_does_not_list_unapproved_linkedin(monkeypatch) -> None:
    monkeypatch.setenv("LINKEDIN_ENABLED", "true")
    monkeypatch.delenv("LINKEDIN_REMOTE_MCP_DISPLAY_APPROVED", raising=False)

    payload = await mcp({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = {tool["name"] for tool in payload["result"]["tools"]}

    assert not any(name.startswith("linkedin_") for name in names)


@pytest.mark.anyio
async def test_mcp_routes_crustdata_tool_to_injected_connector(monkeypatch) -> None:
    class FakeCrustdataConnector:
        async def execute(self, tool, arguments, context=None):
            return ConnectorResult(
                connector="crustdata",
                tool=tool,
                items=[
                    {"provider": "crustdata", "provider_record_id": arguments["person_ref"]}
                ],
                provenance=ConnectorProvenance(
                    provider="crustdata", access_mode="licensed_core"
                ),
            )

        async def close(self):
            return None

    monkeypatch.setenv("CRUSTDATA_ENABLED", "true")
    monkeypatch.setenv("CRUSTDATA_API_KEY", "test-key")
    monkeypatch.setenv("CRUSTDATA_CONTRACT_REVIEW_ID", "review-1")
    monkeypatch.setenv("CRUSTDATA_ALLOWED_PURPOSES", "sales_research")
    monkeypatch.setenv("CRUSTDATA_DEFAULT_PURPOSE", "sales_research")
    monkeypatch.setenv("CRUSTDATA_CURSOR_SECRET", "p" * 32)
    monkeypatch.setattr(
        app.state,
        "crustdata_connector_factory",
        FakeCrustdataConnector,
        raising=False,
    )

    listed = await mcp({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert "crustdata_get_person" in names

    called = await mcp(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "crustdata_get_person",
                "arguments": {"person_ref": "person-1"},
            },
        }
    )
    assert called["result"]["isError"] is False
    assert called["result"]["structuredContent"]["items"][0] == {
        "provider": "crustdata",
        "provider_record_id": "person-1",
    }


@pytest.mark.anyio
async def test_mcp_lists_installed_crustdata_capabilities(monkeypatch) -> None:
    monkeypatch.setenv("CRUSTDATA_ENABLED", "true")
    monkeypatch.setenv("CRUSTDATA_API_KEY", "test-key")
    monkeypatch.setenv("CRUSTDATA_CONTRACT_REVIEW_ID", "review-1")
    monkeypatch.setenv("CRUSTDATA_ALLOWED_PURPOSES", "sales_research")
    monkeypatch.setenv("CRUSTDATA_DEFAULT_PURPOSE", "sales_research")
    monkeypatch.setenv("CRUSTDATA_CURSOR_SECRET", "p" * 32)
    monkeypatch.setenv("CRUSTDATA_ENABLE_PERSON_POSTS", "true")
    monkeypatch.setenv("CRUSTDATA_ENABLE_POST_ENGAGERS", "true")
    monkeypatch.setenv("CRUSTDATA_ENABLE_BUSINESS_CONTACT", "true")
    monkeypatch.setenv("CRUSTDATA_ENABLE_LIVE_PROFILE_REFRESH", "true")

    listed = await mcp({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = {tool["name"] for tool in listed["result"]["tools"]}

    assert "crustdata_search_people" in names
    assert "crustdata_list_person_posts" in names
    assert "crustdata_get_post_engagers" in names
    assert "crustdata_get_business_contacts" in names
    assert "crustdata_refresh_people" in names
    assert "crustdata_get_company_headcount_history" not in names


def test_readiness_accepts_installed_crustdata_adapter(monkeypatch) -> None:
    monkeypatch.setenv("CRUSTDATA_ENABLED", "true")
    monkeypatch.setenv("CRUSTDATA_API_KEY", "test-key")
    monkeypatch.setenv("CRUSTDATA_CONTRACT_REVIEW_ID", "review-1")
    monkeypatch.setenv("CRUSTDATA_ALLOWED_PURPOSES", "sales_research")
    monkeypatch.setenv("CRUSTDATA_DEFAULT_PURPOSE", "sales_research")
    monkeypatch.setenv("CRUSTDATA_CURSOR_SECRET", "p" * 32)
    response = Response()

    payload = ready(response)

    assert payload["connectors"]["crustdata"] == {"status": "ready"}


def test_readiness_requires_crustdata_api_key(monkeypatch) -> None:
    monkeypatch.setenv("CRUSTDATA_ENABLED", "true")
    monkeypatch.delenv("CRUSTDATA_API_KEY", raising=False)
    monkeypatch.setenv("CRUSTDATA_CONTRACT_REVIEW_ID", "review-1")
    monkeypatch.setenv("CRUSTDATA_ALLOWED_PURPOSES", "sales_research")
    monkeypatch.setenv("CRUSTDATA_DEFAULT_PURPOSE", "sales_research")
    monkeypatch.setenv("CRUSTDATA_CURSOR_SECRET", "p" * 32)
    response = Response()

    payload = ready(response)

    assert response.status_code == 503
    assert payload["connectors"]["crustdata"]["code"] == "credential_missing"


def test_readiness_blocks_unreviewed_linkedin_crustdata_combination(monkeypatch) -> None:
    monkeypatch.setenv("LINKEDIN_ENABLED", "true")
    monkeypatch.setenv("CRUSTDATA_ENABLED", "true")
    monkeypatch.delenv("LINKEDIN_CRUSTDATA_ISOLATION_APPROVED", raising=False)
    response = Response()

    payload = ready(response)

    assert response.status_code == 503
    assert payload["connectors"]["linkedin"]["code"] == "access_not_approved"
    assert payload["connectors"]["crustdata"]["code"] == "access_not_approved"
