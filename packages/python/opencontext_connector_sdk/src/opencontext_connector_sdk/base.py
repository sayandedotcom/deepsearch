from abc import ABC, abstractmethod
from typing import Any

from opencontext_connector_sdk.models import ConnectorManifest, ConnectorResult, ToolContext


class Connector(ABC):
    @abstractmethod
    def manifest(self) -> ConnectorManifest:
        """Return public metadata and tool definitions for this connector."""

    @abstractmethod
    async def execute(
        self, tool: str, arguments: dict[str, Any], context: ToolContext | None = None
    ) -> ConnectorResult:
        """Validate and execute a connector tool."""
