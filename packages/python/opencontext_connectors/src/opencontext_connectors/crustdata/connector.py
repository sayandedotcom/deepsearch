from typing import Any

from opencontext_connector_sdk import (
    Connector,
    ConnectorExecutionError,
    ConnectorResult,
    ToolContext,
)

from opencontext_connectors.crustdata.config import CrustdataConfig
from opencontext_connectors.crustdata.manifest import manifest
from opencontext_connectors.shared.professional_data.connector import ProfessionalConnector
from opencontext_connectors.shared.professional_data.providers import (
    ProfessionalDataProvider,
    create_provider,
)


class CrustdataConnector(Connector):
    """Public Crustdata identity backed by the provider-neutral policy layer."""

    def __init__(
        self,
        config=None,
        provider: ProfessionalDataProvider | None = None,
    ) -> None:
        resolved_config = config or CrustdataConfig.from_env()
        resolved_provider = provider or create_provider(resolved_config)
        self._delegate = ProfessionalConnector(resolved_config, resolved_provider)

    def manifest(self):  # type intentionally inferred for SDK compatibility
        capabilities = self._delegate.config.capabilities & self._delegate.provider.capabilities
        return manifest(capabilities)

    async def close(self) -> None:
        await self._delegate.close()

    async def execute(
        self, tool: str, arguments: dict[str, Any], context: ToolContext | None = None
    ) -> ConnectorResult:
        if not tool.startswith("crustdata_"):
            raise ConnectorExecutionError("invalid_input", f"Unknown Crustdata tool: {tool}.")
        internal_tool = f"professional_{tool.removeprefix('crustdata_')}"
        try:
            result = await self._delegate.execute(internal_tool, arguments, context)
        except KeyError as exc:
            raise ConnectorExecutionError(
                "invalid_input", f"Unknown Crustdata tool: {tool}."
            ) from exc
        result.connector = "crustdata"
        result.tool = tool
        return result
