from typing import Any

import httpx
import pytest
from opencontext_connector_sdk import ConnectorExecutionError, ToolContext
from opencontext_connectors.linkedin.client import LinkedInClient
from opencontext_connectors.linkedin.config import LinkedInConfig
from opencontext_connectors.linkedin.connector import LinkedInConnector
from opencontext_connectors.linkedin.oauth import StaticLinkedInTokenProvider


def config(**overrides: Any) -> LinkedInConfig:
    values: dict[str, Any] = {
        "enabled": True,
        "access_mode": "official_identity",
        "access_token": "test-member-token",
        "allow_static_token": True,
        "remote_mcp_display_approved": True,
    }
    values.update(overrides)
    return LinkedInConfig(**values)


def community_config(**overrides: Any) -> LinkedInConfig:
    values: dict[str, Any] = {
        "access_mode": "official_community_development",
        "community_management_approved": True,
        "allowed_organization_ids": ("123",),
        "cursor_secret": "l" * 32,
    }
    values.update(overrides)
    return config(**values)


def connector_with_handler(
    connector_config: LinkedInConfig, handler: Any
) -> tuple[LinkedInConnector, httpx.AsyncClient]:
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    token_provider = StaticLinkedInTokenProvider(connector_config)
    client = LinkedInClient(connector_config, token_provider, http_client)
    return LinkedInConnector(connector_config, client, token_provider), http_client


@pytest.mark.anyio
async def test_get_me_uses_oidc_userinfo_and_returns_only_lite_claims() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "sub": "member-subject",
                "name": "Ada Example",
                "email": "ada@example.test",
                "email_verified": True,
                "headline": "must not be copied",
            },
        )

    connector, http_client = connector_with_handler(config(), handler)
    result = await connector.execute("linkedin_get_me", {})
    await http_client.aclose()

    assert result.items == [
        {
            "subject": "member-subject",
            "name": "Ada Example",
            "given_name": None,
            "family_name": None,
            "picture": None,
            "locale": None,
            "email": "ada@example.test",
            "email_verified": True,
        }
    ]
    assert result.provenance is not None
    assert result.provenance.provider == "linkedin_api"
    assert seen[0].url.path == "/v2/userinfo"
    assert seen[0].headers["authorization"] == "Bearer test-member-token"
    assert "linkedin-version" not in seen[0].headers


@pytest.mark.anyio
async def test_list_organizations_filters_allowlist_and_signs_cursor() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "elements": [
                    {
                        "organizationTarget": "urn:li:organization:123",
                        "role": "ADMINISTRATOR",
                        "state": "APPROVED",
                        "roleAssignee": "urn:li:person:member",
                    },
                    {
                        "organizationTarget": "urn:li:organization:999",
                        "role": "ADMINISTRATOR",
                        "state": "APPROVED",
                    },
                ],
                "paging": {"start": 0, "count": 2, "total": 3, "links": []},
            },
        )

    connector, http_client = connector_with_handler(community_config(), handler)
    result = await connector.execute(
        "linkedin_list_administered_organizations", {"limit": 2}
    )
    await http_client.aclose()

    assert [item["organization_id"] for item in result.items] == ["123"]
    assert result.warnings[0].code == "organization_filtered"
    assert result.next_cursor is not None
    assert seen[0].url.path == "/rest/organizationAcls"
    assert seen[0].url.params["q"] == "roleAssignee"
    assert seen[0].headers["linkedin-version"] == "202604"
    assert seen[0].headers["x-restli-protocol-version"] == "2.0.0"
    assert seen[0].headers["x-restli-method"] == "FINDER"


@pytest.mark.anyio
async def test_get_organization_checks_current_role_before_lookup() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("organizationAcls"):
            return httpx.Response(
                200,
                json={
                    "elements": [
                        {
                            "organizationTarget": "urn:li:organization:123",
                            "role": "ADMINISTRATOR",
                            "state": "APPROVED",
                        }
                    ],
                    "paging": {"start": 0, "count": 100, "total": 1, "links": []},
                },
            )
        return httpx.Response(
            200,
            json={
                "id": 123,
                "localizedName": "Example Company",
                "vanityName": "example-company",
                "localizedWebsite": "https://example.test",
                "primaryOrganizationType": "NONE",
            },
        )

    connector, http_client = connector_with_handler(community_config(), handler)
    result = await connector.execute(
        "linkedin_get_organization", {"organization_ref": "urn:li:organization:123"}
    )
    await http_client.aclose()

    assert [request.url.path for request in seen] == [
        "/rest/organizationAcls",
        "/rest/organizations/123",
    ]
    assert result.items[0]["id"] == "123"
    assert result.items[0]["localized_name"] == "Example Company"
    assert result.usage.requests == 2


@pytest.mark.anyio
async def test_non_allowlisted_organization_is_rejected_before_request() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    connector, http_client = connector_with_handler(community_config(), handler)
    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute(
            "linkedin_get_organization", {"organization_ref": "999"}
        )
    await http_client.aclose()

    assert exc.value.code == "organization_not_authorized"
    assert called is False


@pytest.mark.anyio
async def test_linkedin_purpose_is_policy_bound() -> None:
    connector, http_client = connector_with_handler(
        config(), lambda request: httpx.Response(200, json={"sub": "member"})
    )
    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute(
            "linkedin_get_me",
            {},
            ToolContext(purpose="sales_research", allowed_purposes=("sales_research",)),
        )
    await http_client.aclose()

    assert exc.value.code == "purpose_not_permitted"


@pytest.mark.anyio
async def test_static_token_is_rejected_without_explicit_local_flag() -> None:
    connector_config = config(allow_static_token=False)
    connector, http_client = connector_with_handler(
        connector_config, lambda request: httpx.Response(200, json={"sub": "member"})
    )
    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute("linkedin_get_me", {})
    await http_client.aclose()

    assert exc.value.code == "credential_missing"
