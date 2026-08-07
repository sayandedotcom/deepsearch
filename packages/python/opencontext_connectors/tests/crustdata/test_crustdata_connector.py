from decimal import Decimal

import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.crustdata import CrustdataConnector
from opencontext_connectors.shared.professional_data.config import ProfessionalConfig
from opencontext_connectors.shared.professional_data.providers import ProviderResponse


class FakeProvider:
    provider_id = "crustdata"
    capabilities = frozenset(
        {
            "people_search",
            "person_lookup",
            "person_batch_lookup",
            "company_search",
            "company_lookup",
            "company_batch_lookup",
            "company_people",
        }
    )

    async def get_people(self, refs, budget):
        return ProviderResponse(
            items=[
                {
                    "provider_record_id": refs[0],
                    "full_name": "Ada Example",
                    "source_urls": ["https://www.linkedin.com/in/ada-example"],
                }
            ]
        )

    async def close(self):
        return None


def _config() -> ProfessionalConfig:
    return ProfessionalConfig(
        enabled=True,
        provider_id="crustdata",
        api_key="test-key",
        api_base_url="https://api.crustdata.com",
        api_version="2025-11-01",
        contract_review_id="review-1",
        allowed_purposes=("sales_research",),
        default_purpose="sales_research",
        cursor_secret="p" * 32,
        default_max_provider_credits=Decimal(10),
    )


def test_manifest_uses_separate_crustdata_identity() -> None:
    connector = CrustdataConnector(_config(), FakeProvider())
    connector_manifest = connector.manifest()

    assert connector_manifest.id == "crustdata"
    assert all(tool.name.startswith("crustdata_") for tool in connector_manifest.tools)
    assert not any(tool.name.startswith("linkedin_") for tool in connector_manifest.tools)


@pytest.mark.anyio
async def test_result_preserves_crustdata_provenance() -> None:
    connector = CrustdataConnector(_config(), FakeProvider())

    result = await connector.execute(
        "crustdata_get_person", {"person_ref": "https://www.linkedin.com/in/ada-example"}
    )

    assert result.connector == "crustdata"
    assert result.tool == "crustdata_get_person"
    assert result.provenance.provider == "crustdata"
    assert result.items[0]["source_urls"] == ["https://www.linkedin.com/in/ada-example"]


@pytest.mark.anyio
async def test_rejects_non_crustdata_tool_name() -> None:
    connector = CrustdataConnector(_config(), FakeProvider())

    with pytest.raises(ConnectorExecutionError, match="Unknown Crustdata tool"):
        await connector.execute("professional_get_person", {"person_ref": "person-1"})
