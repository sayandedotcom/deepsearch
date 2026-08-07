from dataclasses import dataclass, field
from typing import Any

from opencontext_connector_sdk import (
    ConnectorExecutionError,
    ConnectorWarning,
    RateLimitObservation,
)


@dataclass(frozen=True)
class ProviderResponse:
    items: list[dict[str, Any]] = field(default_factory=list)
    next_cursor: str | None = None
    missing_ids: list[str] = field(default_factory=list)
    warnings: list[ConnectorWarning] = field(default_factory=list)
    requests: int = 1
    quota: dict[str, int] = field(default_factory=dict)
    rate_limits: list[RateLimitObservation] = field(default_factory=list)
    total_estimate: int | None = None


class ProfessionalDataProvider:
    """Provider adapter contract for separately licensed professional data."""

    provider_id: str
    capabilities: frozenset[str]

    async def search_people(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        return self._unsupported("people_search")

    async def get_people(
        self, refs: list[str], options: dict[str, Any] | None = None
    ) -> ProviderResponse:
        return self._unsupported("person_lookup")

    async def search_companies(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        return self._unsupported("company_search")

    async def get_companies(
        self, refs: list[str], options: dict[str, Any] | None = None
    ) -> ProviderResponse:
        return self._unsupported("company_lookup")

    async def list_company_people(
        self,
        company_ref: str,
        filters: dict[str, Any],
        *,
        cursor: str | None,
        limit: int,
    ) -> ProviderResponse:
        return self._unsupported("company_people")

    async def list_person_posts(
        self,
        person_ref: str,
        filters: dict[str, Any],
        *,
        cursor: str | None,
        limit: int,
    ) -> ProviderResponse:
        return self._unsupported("person_posts")

    async def search_people_by_activity(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        return self._unsupported("people_activity_search")

    async def get_post_engagers(self, post_url: str, options: dict[str, Any]) -> ProviderResponse:
        return self._unsupported("post_engagers")

    async def get_business_contacts(
        self, person_refs: list[str], options: dict[str, Any]
    ) -> ProviderResponse:
        return self._unsupported("business_contact")

    async def refresh_people(
        self, person_refs: list[str], options: dict[str, Any]
    ) -> ProviderResponse:
        return self._unsupported("live_profile_refresh")

    async def get_company_headcount_history(
        self, company_refs: list[str], filters: dict[str, Any]
    ) -> ProviderResponse:
        return self._unsupported("company_headcount_history")

    async def close(self) -> None:
        return None

    @staticmethod
    def _unsupported(capability: str) -> ProviderResponse:
        raise ConnectorExecutionError(
            "capability_unavailable", f"Professional provider lacks {capability}."
        )
