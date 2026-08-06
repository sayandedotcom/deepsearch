import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from opencontext_connector_sdk import ConnectorExecutionError


@dataclass(frozen=True)
class XConfig:
    bearer_token: str | None = None
    access_mode: str = "official_public"
    api_base_url: str = "https://api.x.com/2"
    timeout_seconds: float = 10.0
    max_retries: int = 2
    default_max_cost_usd: Decimal | None = None
    post_read_cost_usd: Decimal = Decimal("0.005")
    user_read_cost_usd: Decimal = Decimal("0.010")
    list_read_cost_usd: Decimal = Decimal("0.005")

    @classmethod
    def from_env(cls) -> "XConfig":
        return cls(
            bearer_token=os.getenv("X_BEARER_TOKEN") or None,
            access_mode=os.getenv("X_ACCESS_MODE", "official_public"),
            api_base_url=os.getenv("X_API_BASE_URL", "https://api.x.com/2").rstrip("/"),
            timeout_seconds=float(os.getenv("X_TIMEOUT_SECONDS", "10")),
            max_retries=int(os.getenv("X_MAX_RETRIES", "2")),
            default_max_cost_usd=_optional_decimal(os.getenv("X_DEFAULT_MAX_COST_USD")),
            post_read_cost_usd=_decimal_env("X_POST_READ_COST_USD", "0.005"),
            user_read_cost_usd=_decimal_env("X_USER_READ_COST_USD", "0.010"),
            list_read_cost_usd=_decimal_env("X_LIST_READ_COST_USD", "0.005"),
        )

    def validate(self) -> None:
        if self.access_mode not in {"official_public", "official_full_archive"}:
            raise ConnectorExecutionError("invalid_input", "Unsupported X access mode.")
        if not self.bearer_token:
            raise ConnectorExecutionError(
                "credential_missing", "X_BEARER_TOKEN is required for the X connector."
            )
        if self.timeout_seconds <= 0 or self.max_retries < 0:
            raise ConnectorExecutionError("invalid_input", "Invalid X client configuration.")
        for name, value in (
            ("X_POST_READ_COST_USD", self.post_read_cost_usd),
            ("X_USER_READ_COST_USD", self.user_read_cost_usd),
            ("X_LIST_READ_COST_USD", self.list_read_cost_usd),
        ):
            if value < 0:
                raise ConnectorExecutionError("invalid_input", f"{name} must not be negative.")

    def require_full_archive(self) -> None:
        if self.access_mode != "official_full_archive":
            raise ConnectorExecutionError(
                "permission_denied", "Full-archive X search is not enabled for this deployment."
            )


def _decimal_env(name: str, default: str) -> Decimal:
    value = os.getenv(name, default)
    parsed = _optional_decimal(value)
    if parsed is None:
        raise ConnectorExecutionError("invalid_input", f"{name} must be a decimal string.")
    return parsed


def _optional_decimal(value: str | None) -> Decimal | None:
    if value is None or not value.strip():
        return None
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ConnectorExecutionError("invalid_input", "Cost values must be decimal strings.") from exc
    if parsed < 0:
        raise ConnectorExecutionError("invalid_input", "Cost values must not be negative.")
    return parsed
