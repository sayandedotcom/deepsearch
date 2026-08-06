import os
from dataclasses import dataclass

from opencontext_connector_sdk import ConnectorExecutionError


@dataclass(frozen=True)
class RedditConfig:
    client_id: str | None = None
    client_secret: str | None = None
    user_agent: str | None = None
    access_mode: str = "official_public"
    api_base_url: str = "https://oauth.reddit.com"
    token_url: str = "https://www.reddit.com/api/v1/access_token"
    timeout_seconds: float = 10.0
    max_retries: int = 2
    access_approved: bool = False
    enable_user_history: bool = False

    @classmethod
    def from_env(cls) -> "RedditConfig":
        return cls(
            client_id=os.getenv("REDDIT_CLIENT_ID") or None,
            client_secret=os.getenv("REDDIT_CLIENT_SECRET") or None,
            user_agent=os.getenv("REDDIT_USER_AGENT") or None,
            access_mode=os.getenv("REDDIT_ACCESS_MODE", "official_public"),
            api_base_url=os.getenv("REDDIT_API_BASE_URL", "https://oauth.reddit.com").rstrip("/"),
            token_url=os.getenv("REDDIT_TOKEN_URL", "https://www.reddit.com/api/v1/access_token"),
            timeout_seconds=float(os.getenv("REDDIT_TIMEOUT_SECONDS", "10")),
            max_retries=int(os.getenv("REDDIT_MAX_RETRIES", "2")),
            access_approved=_boolean_env("REDDIT_API_ACCESS_APPROVED", False),
            enable_user_history=_boolean_env("REDDIT_ENABLE_USER_HISTORY", False),
        )

    def validate(self) -> None:
        if self.access_mode not in {"official_public", "official_commercial"}:
            raise ConnectorExecutionError("invalid_input", "Unsupported Reddit access mode.")
        if not self.client_id or not self.client_secret:
            raise ConnectorExecutionError(
                "credential_missing",
                "REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET are required for the Reddit connector.",
            )
        if not self.user_agent or not _descriptive_user_agent(self.user_agent):
            raise ConnectorExecutionError(
                "credential_missing",
                "A descriptive REDDIT_USER_AGENT with an operator contact is required.",
            )
        if not self.access_approved:
            raise ConnectorExecutionError(
                "access_not_approved",
                "Reddit API access must be approved for this deployment before use.",
            )
        if self.timeout_seconds <= 0 or self.max_retries < 0:
            raise ConnectorExecutionError("invalid_input", "Invalid Reddit client configuration.")
        if not self.api_base_url.startswith("https://") or not self.token_url.startswith(
            "https://"
        ):
            raise ConnectorExecutionError("invalid_input", "Reddit API URLs must use HTTPS.")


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


def _descriptive_user_agent(value: str) -> bool:
    normalized = value.strip().lower()
    return (
        len(normalized) >= 12
        and "opencontext" in normalized
        and ("/u/" in normalized or "@" in normalized)
        and normalized not in {"change-me", "python", "httpx"}
    )
