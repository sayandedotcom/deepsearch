from dataclasses import replace

from opencontext_connector_sdk import ConnectorManifest

from opencontext_connectors.shared.professional_data.config import ALL_CAPABILITIES
from opencontext_connectors.shared.professional_data.manifest import (
    manifest as professional_manifest,
)


def manifest(capabilities: frozenset[str] = ALL_CAPABILITIES) -> ConnectorManifest:
    internal = professional_manifest(capabilities)
    return ConnectorManifest(
        id="crustdata",
        name="Crustdata",
        category="people_companies_jobs",
        description="Search and enrich licensed people and company data through Crustdata.",
        compliance_notes=(
            "Crustdata is separate from the official LinkedIn connector. LinkedIn URLs are "
            "source identifiers, not evidence that LinkedIn's official API supplied a record."
        ),
        tools=[
            replace(tool, name=_public_tool_name(tool.name))
            for tool in internal.tools
        ],
    )


def _public_tool_name(name: str) -> str:
    if not name.startswith("professional_"):
        raise ValueError(f"Unexpected internal professional tool name: {name}")
    return f"crustdata_{name.removeprefix('professional_')}"
