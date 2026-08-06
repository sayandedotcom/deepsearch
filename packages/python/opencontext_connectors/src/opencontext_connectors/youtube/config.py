import os
from dataclasses import dataclass

from opencontext_connector_sdk import ConnectorExecutionError


@dataclass(frozen=True)
class YouTubeConfig:
    api_key: str | None = None
    access_mode: str = "official_public"
    api_base_url: str = "https://www.googleapis.com/youtube/v3"
    timeout_seconds: float = 10.0
    max_retries: int = 2

    @classmethod
    def from_env(cls) -> "YouTubeConfig":
        return cls(
            api_key=os.getenv("YOUTUBE_API_KEY") or None,
            access_mode=os.getenv("YOUTUBE_ACCESS_MODE", "official_public"),
            api_base_url=os.getenv(
                "YOUTUBE_API_BASE_URL", "https://www.googleapis.com/youtube/v3"
            ).rstrip("/"),
            timeout_seconds=float(os.getenv("YOUTUBE_TIMEOUT_SECONDS", "10")),
            max_retries=int(os.getenv("YOUTUBE_MAX_RETRIES", "2")),
        )

    def validate(self) -> None:
        if self.access_mode not in {"official_public", "official_owner", "licensed_provider"}:
            raise ConnectorExecutionError("invalid_input", "Unsupported YouTube access mode.")
        if self.access_mode != "official_public":
            raise ConnectorExecutionError(
                "invalid_input", "Only official_public YouTube access is implemented in this build."
            )
        if not self.api_key:
            raise ConnectorExecutionError(
                "credential_missing", "YOUTUBE_API_KEY is required for the YouTube connector."
            )
        if self.timeout_seconds <= 0 or self.max_retries < 0:
            raise ConnectorExecutionError("invalid_input", "Invalid YouTube client configuration.")
