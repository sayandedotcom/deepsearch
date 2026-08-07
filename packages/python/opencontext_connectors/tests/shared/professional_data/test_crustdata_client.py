import httpx
import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.shared.professional_data.config import ProfessionalConfig
from opencontext_connectors.shared.professional_data.providers.crustdata_client import (
    CrustdataClient,
)


def config() -> ProfessionalConfig:
    return ProfessionalConfig(
        provider_id="crustdata",
        api_key="secret-key",
        api_version="2025-11-01",
        max_retries=0,
    )


@pytest.mark.anyio
async def test_client_sends_versioned_bearer_request() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.crustdata.com/person/search"
        assert request.headers["authorization"] == "Bearer secret-key"
        assert request.headers["x-api-version"] == "2025-11-01"
        return httpx.Response(
            200,
            json={"profiles": []},
            headers={"x-ratelimit-remaining": "29"},
        )

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = CrustdataClient(config(), http)

    body, headers = await client.post("/person/search", {"filters": {}})

    assert body == {"profiles": []}
    assert headers == {"x-ratelimit-remaining": "29"}
    await http.aclose()


@pytest.mark.anyio
async def test_client_maps_credit_exhaustion_without_leaking_provider_message() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            402,
            json={
                "error": {
                    "type": "insufficient_credits",
                    "message": "account-specific secret message",
                }
            },
        )

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = CrustdataClient(config(), http)

    with pytest.raises(ConnectorExecutionError) as exc:
        await client.post("/person/search", {"filters": {}})

    assert exc.value.code == "credits_exhausted"
    assert "account-specific" not in exc.value.message
    assert exc.value.details["provider_error_type"] == "insufficient_credits"
    await http.aclose()


@pytest.mark.anyio
async def test_client_maps_empty_rate_limit_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, content=b"")

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = CrustdataClient(config(), http)

    with pytest.raises(ConnectorExecutionError) as exc:
        await client.post("/person/search", {"filters": {}})

    assert exc.value.code == "rate_limited"
    assert exc.value.retryable is True
    await http.aclose()
