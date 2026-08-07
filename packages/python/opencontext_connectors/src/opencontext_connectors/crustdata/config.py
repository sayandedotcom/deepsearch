import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from opencontext_connector_sdk import ConnectorExecutionError

from opencontext_connectors.shared.professional_data.config import ProfessionalConfig


@dataclass(frozen=True)
class CrustdataConfig(ProfessionalConfig):
    """Build the internal professional-data contract from Crustdata-specific settings."""

    @classmethod
    def from_env(cls) -> "CrustdataConfig":
        return cls(
            enabled=_boolean_env("CRUSTDATA_ENABLED", False),
            provider_id="crustdata",
            api_key=os.getenv("CRUSTDATA_API_KEY") or None,
            api_base_url=os.getenv("CRUSTDATA_BASE_URL", "https://api.crustdata.com") or None,
            api_version=os.getenv("CRUSTDATA_API_VERSION", "2025-11-01") or None,
            access_mode=os.getenv("CRUSTDATA_ACCESS_MODE", "licensed_core"),
            contract_review_id=os.getenv("CRUSTDATA_CONTRACT_REVIEW_ID") or None,
            allowed_purposes=_csv_env("CRUSTDATA_ALLOWED_PURPOSES"),
            default_purpose=os.getenv("CRUSTDATA_DEFAULT_PURPOSE") or None,
            cursor_secret=os.getenv("CRUSTDATA_CURSOR_SECRET") or None,
            cursor_ttl_seconds=int(os.getenv("CRUSTDATA_CURSOR_TTL_SECONDS", "900")),
            timeout_seconds=float(os.getenv("CRUSTDATA_TIMEOUT_SECONDS", "10")),
            max_retries=int(os.getenv("CRUSTDATA_MAX_RETRIES", "2")),
            enable_person_posts=_boolean_env("CRUSTDATA_ENABLE_PERSON_POSTS", False),
            enable_activity_search=_boolean_env("CRUSTDATA_ENABLE_ACTIVITY_SEARCH", False),
            enable_post_engagers=_boolean_env("CRUSTDATA_ENABLE_POST_ENGAGERS", False),
            enable_business_contact=_boolean_env("CRUSTDATA_ENABLE_BUSINESS_CONTACT", False),
            enable_live_profile_refresh=_boolean_env(
                "CRUSTDATA_ENABLE_LIVE_PROFILE_REFRESH", False
            ),
            enable_headcount_history=_boolean_env(
                "CRUSTDATA_ENABLE_HEADCOUNT_HISTORY", False
            ),
            default_max_cost_usd=_decimal_env("CRUSTDATA_DEFAULT_MAX_COST_USD"),
            default_max_provider_credits=_decimal_env(
                "CRUSTDATA_DEFAULT_MAX_PROVIDER_CREDITS"
            ),
            isolation_approved=_boolean_env(
                "LINKEDIN_CRUSTDATA_ISOLATION_APPROVED", False
            ),
        )

    def validate(self) -> None:
        super().validate()
        if self.provider_id != "crustdata":
            raise ConnectorExecutionError(
                "provider_contract_disabled", "The Crustdata connector requires Crustdata."
            )
        if not self.api_key:
            raise ConnectorExecutionError(
                "credential_missing", "CRUSTDATA_API_KEY is required."
            )


def _boolean_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ConnectorExecutionError("invalid_input", f"{name} must be a boolean.")


def _csv_env(name: str) -> tuple[str, ...]:
    value = os.getenv(name, "")
    return tuple(dict.fromkeys(part.strip() for part in value.split(",") if part.strip()))


def _decimal_env(name: str) -> Decimal | None:
    value = os.getenv(name)
    if value is None or not value.strip():
        return None
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ConnectorExecutionError("invalid_input", f"{name} must be a decimal.") from exc
    if parsed < 0:
        raise ConnectorExecutionError("invalid_input", f"{name} must not be negative.")
    return parsed
