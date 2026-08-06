from dataclasses import asdict, dataclass, field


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
