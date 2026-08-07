from typing import Any

import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.shared.professional_data.config import ProfessionalConfig
from opencontext_connectors.shared.professional_data.providers.crustdata import (
    CrustdataProvider,
)


class StubClient:
    def __init__(self, responses: list[tuple[Any, dict[str, str]]]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.closed = False

    async def post(self, path: str, payload: dict[str, Any]):
        self.calls.append((path, payload))
        return self.responses.pop(0)

    async def close(self) -> None:
        self.closed = True


def config() -> ProfessionalConfig:
    return ProfessionalConfig(
        enabled=True,
        provider_id="crustdata",
        api_key="test-key",
        contract_review_id="review-2026-08",
        allowed_purposes=("sales_research",),
        default_purpose="sales_research",
        cursor_secret="c" * 32,
    )


@pytest.mark.anyio
async def test_person_search_maps_filters_profiles_usage_and_rate_limits() -> None:
    client = StubClient(
        [
            (
                {
                    "profiles": [
                        {
                            "crustdata_person_id": 42,
                            "basic_profile": {
                                "name": "Ada Example",
                                "headline": "VP, Fraud Strategy",
                                "location": {"full_location": "New York, US"},
                            },
                            "social_handles": {
                                "professional_network_identifier": {
                                    "profile_url": "https://www.linkedin.com/in/ada-example"
                                }
                            },
                            "experience": {
                                "employment_details": {
                                    "current": [
                                        {
                                            "crustdata_company_id": 7,
                                            "name": "Block",
                                            "title": "VP, Fraud Strategy",
                                        }
                                    ]
                                }
                            },
                            "contact": {
                                "business_emails": [{"email": "must-not-pass@example.test"}]
                            },
                            "updated_at": "2026-08-01T00:00:00Z",
                        }
                    ],
                    "next_cursor": "next",
                    "total_count": 246,
                },
                {
                    "x-ratelimit-limit": "30",
                    "x-ratelimit-remaining": "29",
                    "x-ratelimit-reset": "60",
                },
            )
        ]
    )
    provider = CrustdataProvider(config(), client)  # type: ignore[arg-type]

    result = await provider.search_people(
        {
            "titles": ["VP"],
            "company_domains": ["block.xyz"],
            "title_match": "contains",
            "current_role_only": True,
            "max_provider_credits": "1",
        },
        cursor=None,
        limit=10,
    )

    assert client.calls[0][0] == "/person/search"
    assert client.calls[0][1]["sorts"] == [{"field": "crustdata_person_id", "order": "asc"}]
    assert result.items[0]["id"] == "42"
    assert result.items[0]["employments"][0]["company_name"] == "Block"
    assert "contact" not in result.items[0]
    assert result.next_cursor == "next"
    assert result.total_estimate == 246
    assert result.quota == {"crustdata_estimated_credit_millis": 30}
    assert result.rate_limits[0].remaining == 29


@pytest.mark.anyio
async def test_contact_enrich_requests_business_email_only() -> None:
    profile = "https://www.linkedin.com/in/ada-example"
    client = StubClient(
        [
            (
                [
                    {
                        "matched_on": profile,
                        "matches": [
                            {
                                "confidence_score": 1.0,
                                "person_data": {
                                    "contact": {
                                        "business_emails": [
                                            {
                                                "email": "ada@example.test",
                                                "status": "deliverable",
                                            }
                                        ],
                                        "personal_emails": ["private@example.test"],
                                    }
                                },
                            }
                        ],
                    }
                ],
                {},
            )
        ]
    )
    provider = CrustdataProvider(config(), client)  # type: ignore[arg-type]

    result = await provider.get_business_contacts([profile], {"max_provider_credits": "1"})

    assert client.calls[0] == (
        "/person/contact/enrich",
        {
            "professional_network_profile_urls": [profile],
            "fields": ["contact.business_emails"],
        },
    )
    assert result.items[0]["business_emails"] == [
        {"email": "ada@example.test", "status": "deliverable"}
    ]
    assert "personal_emails" not in result.items[0]
    assert result.quota == {"crustdata_estimated_credit_millis": 1000}


@pytest.mark.anyio
async def test_post_engagers_normalize_reactors_and_comments() -> None:
    post_url = "https://www.linkedin.com/posts/example"
    client = StubClient(
        [
            (
                {
                    "posts": [
                        {
                            "reactors": [
                                {
                                    "profile_url": "https://www.linkedin.com/in/reactor",
                                    "name": "Rae Actor",
                                    "reaction_type": "LIKE",
                                }
                            ],
                            "comments": [
                                {
                                    "commenter_profile_url": "https://www.linkedin.com/in/commenter",
                                    "commenter_name": "Cam Enter",
                                    "comment_text": "Useful",
                                }
                            ],
                        }
                    ]
                },
                {},
            )
        ]
    )
    provider = CrustdataProvider(config(), client)  # type: ignore[arg-type]

    result = await provider.get_post_engagers(
        post_url,
        {
            "include_reactors": True,
            "include_comments": True,
            "max_reactors": 100,
            "max_comments": 50,
            "max_provider_credits": "10",
        },
    )

    assert client.calls[0][1]["fields"] == "reactors,comments"
    assert [item["engagement_type"] for item in result.items] == [
        "reaction",
        "comment",
    ]
    assert result.quota == {"crustdata_estimated_credit_millis": 10000}


@pytest.mark.anyio
async def test_credit_ceiling_rejects_before_provider_call() -> None:
    client = StubClient([])
    provider = CrustdataProvider(config(), client)  # type: ignore[arg-type]

    with pytest.raises(ConnectorExecutionError) as exc:
        await provider.search_people(
            {"titles": ["CTO"], "max_provider_credits": "0.10"},
            cursor=None,
            limit=10,
        )

    assert exc.value.code == "cost_limit_exceeded"
    assert client.calls == []


@pytest.mark.anyio
async def test_paid_request_requires_a_credit_ceiling() -> None:
    client = StubClient([])
    provider = CrustdataProvider(config(), client)  # type: ignore[arg-type]

    with pytest.raises(ConnectorExecutionError) as exc:
        await provider.search_people(
            {"titles": ["CTO"]},
            cursor=None,
            limit=10,
        )

    assert exc.value.code == "cost_limit_exceeded"
    assert client.calls == []


@pytest.mark.anyio
async def test_activity_search_rejects_filters_it_cannot_enforce() -> None:
    client = StubClient([])
    provider = CrustdataProvider(config(), client)  # type: ignore[arg-type]

    with pytest.raises(ConnectorExecutionError) as exc:
        await provider.search_people_by_activity(
            {
                "activity_query": "AI coding agents",
                "company_domains": ["example.com"],
                "max_provider_credits": "10",
            },
            cursor=None,
            limit=10,
        )

    assert exc.value.code == "capability_unavailable"
    assert exc.value.details["unsupported_filters"] == ["company_domains"]
    assert client.calls == []
