import os
import re
from dataclasses import dataclass

from opencontext_connector_sdk import ConnectorExecutionError

_API_VERSION = re.compile(r"^20[0-9]{4}$")
_ORGANIZATION_ID = re.compile(r"^[0-9]{1,19}$")


@dataclass(frozen=True)
class LinkedInConfig:
    enabled: bool = False
    access_mode: str = "official_identity"
    access_token: str | None = None
    allow_static_token: bool = False
    api_base_url: str = "https://api.linkedin.com"
    api_version: str = "202604"
    timeout_seconds: float = 10.0
    max_retries: int = 2
    remote_mcp_display_approved: bool = False
    community_management_approved: bool = False
    allowed_organization_ids: tuple[str, ...] = ()
    cursor_secret: str | None = None
    cursor_ttl_seconds: int = 900

    @classmethod
    def from_env(cls) -> "LinkedInConfig":
        return cls(
            enabled=_boolean_env("LINKEDIN_ENABLED", False),
            access_mode=os.getenv("LINKEDIN_ACCESS_MODE", "official_identity"),
            access_token=os.getenv("LINKEDIN_STATIC_ACCESS_TOKEN") or None,
            allow_static_token=_boolean_env("LINKEDIN_ALLOW_STATIC_TOKEN", False),
            api_base_url=os.getenv("LINKEDIN_API_BASE_URL", "https://api.linkedin.com").rstrip(
                "/"
            ),
            api_version=os.getenv("LINKEDIN_API_VERSION", "202604"),
            timeout_seconds=float(os.getenv("LINKEDIN_TIMEOUT_SECONDS", "10")),
            max_retries=int(os.getenv("LINKEDIN_MAX_RETRIES", "2")),
            remote_mcp_display_approved=_boolean_env(
                "LINKEDIN_REMOTE_MCP_DISPLAY_APPROVED", False
            ),
            community_management_approved=_boolean_env(
                "LINKEDIN_COMMUNITY_MANAGEMENT_APPROVED", False
            ),
            allowed_organization_ids=_csv_env("LINKEDIN_ALLOWED_ORGANIZATION_IDS"),
            cursor_secret=os.getenv("LINKEDIN_CURSOR_SECRET") or None,
            cursor_ttl_seconds=int(os.getenv("LINKEDIN_CURSOR_TTL_SECONDS", "900")),
        )

    @property
    def community_enabled(self) -> bool:
        return self.access_mode in {
            "official_community_development",
            "official_community_standard",
        }

    def validate(self, *, community: bool = False) -> None:
        if not self.enabled:
            raise ConnectorExecutionError(
                "access_not_approved", "LinkedIn Official is disabled for this deployment."
            )
        if self.access_mode not in {
            "official_identity",
            "official_community_development",
            "official_community_standard",
        }:
            raise ConnectorExecutionError("invalid_input", "Unsupported LinkedIn access mode.")
        if not self.remote_mcp_display_approved:
            raise ConnectorExecutionError(
                "access_not_approved",
                "LinkedIn MCP display must be approved for this deployment before use.",
            )
        if not self.api_base_url.startswith("https://"):
            raise ConnectorExecutionError("invalid_input", "LinkedIn API URL must use HTTPS.")
        if not _API_VERSION.fullmatch(self.api_version):
            raise ConnectorExecutionError(
                "invalid_input", "LINKEDIN_API_VERSION must use YYYYMM format."
            )
        if self.timeout_seconds <= 0 or self.max_retries < 0:
            raise ConnectorExecutionError("invalid_input", "Invalid LinkedIn client configuration.")
        if community:
            self.require_community_management()

    def require_community_management(self) -> None:
        if not self.community_enabled or not self.community_management_approved:
            raise ConnectorExecutionError(
                "access_not_approved", "LinkedIn Community Management access is not approved."
            )
        if not self.allowed_organization_ids or not all(
            _ORGANIZATION_ID.fullmatch(item) for item in self.allowed_organization_ids
        ):
            raise ConnectorExecutionError(
                "organization_not_authorized",
                "At least one valid allowlisted LinkedIn organization is required.",
            )
        if not self.cursor_secret or len(self.cursor_secret) < 32:
            raise ConnectorExecutionError(
                "credential_missing", "LINKEDIN_CURSOR_SECRET must contain at least 32 characters."
            )
        if self.cursor_ttl_seconds <= 0:
            raise ConnectorExecutionError("invalid_input", "Invalid LinkedIn cursor lifetime.")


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
    return tuple(
        dict.fromkeys(part.strip() for part in os.getenv(name, "").split(",") if part.strip())
    )
