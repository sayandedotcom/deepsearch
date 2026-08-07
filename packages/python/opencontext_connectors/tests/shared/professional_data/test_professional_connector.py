from decimal import Decimal
from typing import Any

import pytest
from opencontext_connector_sdk import ConnectorExecutionError, ToolContext
from opencontext_connectors.shared.professional_data.config import (
    ALL_CAPABILITIES,
    ProfessionalConfig,
)
from opencontext_connectors.shared.professional_data.connector import ProfessionalConnector
from opencontext_connectors.shared.professional_data.providers import (
    ProfessionalDataProvider,
    ProviderResponse,
)


class FakeProvider(ProfessionalDataProvider):
    provider_id = "licensed_test"
    capabilities = ALL_CAPABILITIES

    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def search_people(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        self.calls.append(("search_people", {"filters": filters, "cursor": cursor, "limit": limit}))
        return ProviderResponse(
            items=[
                {
                    "id": "person-1",
                    "name": "Ada Example",
                    "headline": "VP, Fraud Strategy",
                    "email": "must-not-leak@example.test",
                    "phone": "+1-555-0100",
                    "normalization": {
                        "version": "1",
                        "email": "must-not-leak@example.test",
                    },
                    "source_urls": ["https://www.linkedin.com/in/ada-example"],
                    "employments": [
                        {
                            "company_id": "company-1",
                            "company_name": "Example",
                            "title": "VP, Fraud Strategy",
                            "current": True,
                        }
                    ],
                    "data_as_of": "2026-08-01",
                }
            ],
            next_cursor=None if cursor else "provider-next",
            total_estimate=6284,
            quota={"provider_credits": 2},
        )

    async def get_people(
        self, refs: list[str], options: dict[str, Any] | None = None
    ) -> ProviderResponse:
        self.calls.append(("get_people", refs))
        items = [{"id": ref, "name": ref} for ref in refs if ref != "missing"]
        return ProviderResponse(items=items, missing_ids=["missing"] if "missing" in refs else [])

    async def search_companies(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        return ProviderResponse(items=[{"id": "company-1", "name": "Example"}])

    async def get_companies(
        self, refs: list[str], options: dict[str, Any] | None = None
    ) -> ProviderResponse:
        return ProviderResponse(items=[{"id": ref, "name": ref} for ref in refs])

    async def list_company_people(
        self,
        company_ref: str,
        filters: dict[str, Any],
        *,
        cursor: str | None,
        limit: int,
    ) -> ProviderResponse:
        return ProviderResponse(items=[{"id": "person-1", "name": "Ada Example"}])

    async def list_person_posts(
        self,
        person_ref: str,
        filters: dict[str, Any],
        *,
        cursor: str | None,
        limit: int,
    ) -> ProviderResponse:
        return ProviderResponse(
            items=[
                {
                    "id": "post-1",
                    "author_record_id": person_ref,
                    "text": "AI coding agents",
                    "source_urls": ["https://example.test/posts/1"],
                }
            ]
        )

    async def search_people_by_activity(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        return ProviderResponse(
            items=[
                {
                    "id": "person-1",
                    "name": "Ada Example",
                    "matching_posts": [
                        {
                            "id": "post-1",
                            "author_record_id": "person-1",
                            "text": "AI coding agents",
                            "source_urls": ["https://example.test/posts/1"],
                        }
                    ],
                }
            ]
        )

    async def get_company_headcount_history(
        self, company_refs: list[str], filters: dict[str, Any]
    ) -> ProviderResponse:
        return ProviderResponse(
            items=[
                {
                    "id": ref,
                    "company_name": ref,
                    "granularity": filters["granularity"],
                    "points": [
                        {
                            "period_start": "2026-01-01",
                            "period_end": "2026-03-31",
                            "value": 100,
                            "value_type": "estimated",
                            "provider_metric": "employee_count",
                        }
                    ],
                }
                for ref in company_refs
            ]
        )

    async def get_post_engagers(self, post_url: str, options: dict[str, Any]) -> ProviderResponse:
        return ProviderResponse(
            items=[
                {
                    "id": "https://www.linkedin.com/in/ada-example",
                    "source_urls": [
                        "https://www.linkedin.com/in/ada-example",
                        post_url,
                    ],
                    "engagement_type": "comment",
                    "comment_text": "Strong point",
                    "name": "Ada Example",
                    "source_post_url": post_url,
                }
            ],
            quota={"provider_credits": 10},
        )

    async def get_business_contacts(
        self, person_refs: list[str], options: dict[str, Any]
    ) -> ProviderResponse:
        self.calls.append(("get_business_contacts", options))
        return ProviderResponse(
            items=[
                {
                    "id": ref,
                    "source_urls": [ref] if ref.startswith("https://") else [],
                    "business_emails": [{"email": "ada@example.test", "status": "deliverable"}],
                    "personal_emails": ["must-not-leak@example.test"],
                    "phone_numbers": ["+1-555-0100"],
                    "match_confidence": 1.0,
                }
                for ref in person_refs
            ]
        )

    async def refresh_people(
        self, person_refs: list[str], options: dict[str, Any]
    ) -> ProviderResponse:
        return ProviderResponse(items=[{"id": ref, "name": "Ada Refreshed"} for ref in person_refs])


def config(**overrides: Any) -> ProfessionalConfig:
    values: dict[str, Any] = {
        "enabled": True,
        "provider_id": "licensed_test",
        "contract_review_id": "review-2026-08",
        "allowed_purposes": ("sales_research",),
        "default_purpose": "sales_research",
        "cursor_secret": "p" * 32,
        "enable_person_posts": True,
        "enable_activity_search": True,
        "enable_post_engagers": True,
        "enable_business_contact": True,
        "enable_live_profile_refresh": True,
        "enable_headcount_history": True,
    }
    values.update(overrides)
    return ProfessionalConfig(**values)


@pytest.mark.anyio
async def test_people_search_is_attributed_filtered_and_honestly_counted() -> None:
    provider = FakeProvider()
    connector = ProfessionalConnector(config(), provider)
    result = await connector.execute(
        "professional_search_people",
        {"titles": ["VP"], "limit": 10},
    )

    assert result.provenance is not None
    assert result.provenance.provider == "licensed_test"
    assert result.items[0]["provider"] == "licensed_test"
    assert result.items[0]["permitted_uses"] == ["sales_research"]
    assert "email" not in result.items[0]
    assert "phone" not in result.items[0]
    assert result.items[0]["normalization"] == {"version": "1"}
    assert result.execution == {
        "records_returned": 1,
        "records_evaluated": 1,
        "purpose": "sales_research",
        "policy_version": "review-2026-08",
        "provider_total_estimate": 6284,
    }
    assert result.has_more is True
    assert [(item.bucket, item.units) for item in result.usage.quota] == [
        ("professional_records_returned", 1),
        ("provider_credits", 2),
    ]

    second = await connector.execute(
        "professional_search_people",
        {"titles": ["VP"], "limit": 10, "cursor": result.next_cursor},
    )
    assert second.has_more is False
    assert provider.calls[-1][1]["cursor"] == "provider-next"


@pytest.mark.anyio
async def test_people_batch_preserves_provider_order_and_missing_ids() -> None:
    connector = ProfessionalConnector(config(), FakeProvider())
    result = await connector.execute(
        "professional_get_people", {"person_refs": ["second", "missing", "first"]}
    )

    assert [item["provider_record_id"] for item in result.items] == ["second", "first"]
    assert result.missing_ids == ["missing"]


@pytest.mark.anyio
async def test_activity_search_requires_and_returns_citable_posts() -> None:
    connector = ProfessionalConnector(config(), FakeProvider())
    result = await connector.execute(
        "professional_search_people_by_activity",
        {"activity_query": "AI coding agents"},
    )

    assert result.items[0]["matching_posts"][0]["text"] == "AI coding agents"
    assert result.items[0]["matching_posts"][0]["source_urls"] == ["https://example.test/posts/1"]


@pytest.mark.anyio
async def test_headcount_keeps_provider_value_type() -> None:
    connector = ProfessionalConnector(config(), FakeProvider())
    result = await connector.execute(
        "professional_get_companies_headcount_history",
        {"company_refs": ["one.com", "two.com"], "granularity": "quarter"},
    )

    assert len(result.items) == 2
    assert result.items[0]["points"][0]["value_type"] == "estimated"


@pytest.mark.anyio
async def test_post_engagers_are_attributed_and_citable() -> None:
    connector = ProfessionalConnector(config(), FakeProvider())
    result = await connector.execute(
        "professional_get_post_engagers",
        {"post_url": "https://www.linkedin.com/posts/example"},
    )

    assert result.items[0]["engagement_type"] == "comment"
    assert result.items[0]["comment_text"] == "Strong point"
    assert result.items[0]["source_post_url"] == "https://www.linkedin.com/posts/example"


@pytest.mark.anyio
async def test_business_contacts_only_return_business_email_records() -> None:
    connector = ProfessionalConnector(config(), FakeProvider())
    result = await connector.execute(
        "professional_get_business_contacts",
        {"person_refs": ["https://www.linkedin.com/in/ada-example"]},
    )

    assert result.items[0]["business_emails"] == [
        {"email": "ada@example.test", "status": "deliverable"}
    ]
    assert "personal_emails" not in result.items[0]
    assert "phone_numbers" not in result.items[0]


@pytest.mark.anyio
async def test_live_profile_refresh_is_separately_gated() -> None:
    connector = ProfessionalConnector(config(enable_live_profile_refresh=False), FakeProvider())

    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute(
            "professional_refresh_people",
            {"person_refs": ["https://www.linkedin.com/in/ada-example"]},
        )

    assert exc.value.code == "capability_unavailable"


@pytest.mark.anyio
async def test_caller_cannot_raise_default_provider_credit_ceiling() -> None:
    provider = FakeProvider()
    connector = ProfessionalConnector(
        config(default_max_provider_credits=Decimal(1)),
        provider,
    )

    await connector.execute(
        "professional_get_business_contacts",
        {
            "person_refs": ["https://www.linkedin.com/in/ada-example"],
            "max_provider_credits": "10",
        },
    )

    assert provider.calls[-1] == (
        "get_business_contacts",
        {"max_provider_credits": "1"},
    )


@pytest.mark.anyio
async def test_workspace_purpose_denial_happens_before_provider_call() -> None:
    provider = FakeProvider()
    connector = ProfessionalConnector(config(default_purpose=None), provider)

    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute(
            "professional_search_people",
            {},
            ToolContext(purpose="recruiting", allowed_purposes=("recruiting",)),
        )

    assert exc.value.code == "purpose_not_permitted"
    assert provider.calls == []


@pytest.mark.anyio
async def test_missing_provider_adapter_fails_closed() -> None:
    connector = ProfessionalConnector(config(), None)

    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute("professional_search_people", {})

    assert exc.value.code == "capability_unavailable"


@pytest.mark.anyio
async def test_cursor_tampering_is_rejected() -> None:
    connector = ProfessionalConnector(config(), FakeProvider())
    first = await connector.execute("professional_search_people", {})
    assert first.next_cursor is not None

    with pytest.raises(ConnectorExecutionError) as exc:
        await connector.execute("professional_search_people", {"cursor": first.next_cursor + "x"})

    assert exc.value.code == "invalid_cursor"
