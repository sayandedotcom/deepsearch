from abc import ABC, abstractmethod

from opencontext_connector_sdk.models import ConnectorManifest


class Connector(ABC):
    @abstractmethod
    def manifest(self) -> ConnectorManifest:
        """Return public metadata and tool definitions for this connector."""
