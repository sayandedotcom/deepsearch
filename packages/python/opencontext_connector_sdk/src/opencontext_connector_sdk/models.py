from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class ConnectorToolParameter:
    name: str
    type: str
    required: bool
    description: str


@dataclass(frozen=True)
class ConnectorTool:
    name: str
    description: str
    parameters: list[ConnectorToolParameter] = field(default_factory=list)
    input_schema: dict[str, Any] = field(default_factory=dict)
    required_capability: str | None = None


@dataclass(frozen=True)
class ConnectorManifest:
    id: str
    name: str
    category: str
    description: str
    compliance_notes: str
    tools: list[ConnectorTool]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class ToolContext:
    """Execution metadata supplied by a transport to a connector."""

    request_id: str | None = None
    locale: str | None = None
    workspace_id: str | None = None
    purpose: str | None = None
    allowed_purposes: tuple[str, ...] = ()
    policy_version: str | None = None
    credentials: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ConnectorWarning:
    code: str
    message: str


@dataclass(frozen=True)
class QuotaUsage:
    bucket: str
    units: int


@dataclass(frozen=True)
class RateLimitObservation:
    operation: str
    used: float | None = None
    remaining: float | None = None
    reset_after_seconds: float | None = None


@dataclass(frozen=True)
class ConnectorUsage:
    requests: int = 0
    quota: list[QuotaUsage] = field(default_factory=list)
    rate_limits: list[RateLimitObservation] = field(default_factory=list)


@dataclass(frozen=True)
class ConnectorProvenance:
    provider: str
    access_mode: str
    observed_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )


@dataclass
class ConnectorResult:
    connector: str
    tool: str
    items: list[dict[str, Any]] = field(default_factory=list)
    next_cursor: str | None = None
    has_more: bool = False
    missing_ids: list[str] = field(default_factory=list)
    warnings: list[ConnectorWarning] = field(default_factory=list)
    provenance: ConnectorProvenance | None = None
    usage: ConnectorUsage = field(default_factory=ConnectorUsage)
    execution: dict[str, Any] = field(default_factory=dict)
    untrusted_content: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
