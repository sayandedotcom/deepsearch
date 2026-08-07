from dataclasses import dataclass
from decimal import Decimal

from opencontext_connector_sdk import ConnectorExecutionError

CORE_CAPABILITIES = frozenset(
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
OPTIONAL_CAPABILITIES = frozenset(
    {
        "person_posts",
        "people_activity_search",
        "post_engagers",
        "business_contact",
        "live_profile_refresh",
        "company_headcount_history",
    }
)
ALL_CAPABILITIES = CORE_CAPABILITIES | OPTIONAL_CAPABILITIES


@dataclass(frozen=True)
class ProfessionalConfig:
    enabled: bool = False
    provider_id: str | None = None
    api_key: str | None = None
    api_base_url: str | None = None
    api_version: str | None = None
    access_mode: str = "licensed_core"
    contract_review_id: str | None = None
    allowed_purposes: tuple[str, ...] = ()
    default_purpose: str | None = None
    cursor_secret: str | None = None
    cursor_ttl_seconds: int = 900
    timeout_seconds: float = 10.0
    max_retries: int = 2
    enable_person_posts: bool = False
    enable_activity_search: bool = False
    enable_post_engagers: bool = False
    enable_business_contact: bool = False
    enable_live_profile_refresh: bool = False
    enable_headcount_history: bool = False
    default_max_cost_usd: Decimal | None = None
    default_max_provider_credits: Decimal | None = None
    isolation_approved: bool = False

    @property
    def capabilities(self) -> frozenset[str]:
        capabilities = set(CORE_CAPABILITIES)
        if self.enable_person_posts:
            capabilities.add("person_posts")
        if self.enable_activity_search:
            capabilities.add("people_activity_search")
        if self.enable_post_engagers:
            capabilities.add("post_engagers")
        if self.enable_business_contact:
            capabilities.add("business_contact")
        if self.enable_live_profile_refresh:
            capabilities.add("live_profile_refresh")
        if self.enable_headcount_history:
            capabilities.add("company_headcount_history")
        return frozenset(capabilities)

    def validate(self) -> None:
        if not self.enabled:
            raise ConnectorExecutionError(
                "access_not_approved", "Professional data is disabled for this deployment."
            )
        if self.access_mode not in {
            "licensed_core",
            "licensed_activity",
            "licensed_contact",
            "licensed_company_intelligence",
        }:
            raise ConnectorExecutionError(
                "invalid_input", "Unsupported professional-data access mode."
            )
        if not self.provider_id or self.provider_id.lower() in {"linkedin", "linkedin_api"}:
            raise ConnectorExecutionError(
                "provider_contract_disabled",
                "A separately licensed professional-data provider must be configured.",
            )
        if not self.contract_review_id:
            raise ConnectorExecutionError(
                "provider_contract_disabled",
                "A reviewed provider contract reference is required.",
            )
        if not self.allowed_purposes:
            raise ConnectorExecutionError(
                "purpose_not_permitted",
                "At least one reviewed professional-data purpose is required.",
            )
        if self.default_purpose and self.default_purpose not in self.allowed_purposes:
            raise ConnectorExecutionError(
                "invalid_input", "The default professional-data purpose is not allowed."
            )
        if not self.cursor_secret or len(self.cursor_secret) < 32:
            raise ConnectorExecutionError(
                "credential_missing",
                "The professional-data cursor secret must contain at least 32 characters.",
            )
        if self.api_base_url and not self.api_base_url.startswith("https://"):
            raise ConnectorExecutionError(
                "invalid_input", "Professional provider API URLs must use HTTPS."
            )
        if self.provider_id == "crustdata" and (
            not self.api_version or not self.api_version.strip()
        ):
            raise ConnectorExecutionError(
                "invalid_input", "Professional provider API version is required."
            )
        if self.timeout_seconds <= 0 or self.max_retries < 0 or self.cursor_ttl_seconds <= 0:
            raise ConnectorExecutionError(
                "invalid_input", "Invalid professional-data client configuration."
            )
