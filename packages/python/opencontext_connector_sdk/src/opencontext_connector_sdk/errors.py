class ConnectorError(Exception):
    """Base connector error."""


class ConnectorNotImplementedError(ConnectorError):
    """Raised when a connector tool is scaffolded but not implemented yet."""
