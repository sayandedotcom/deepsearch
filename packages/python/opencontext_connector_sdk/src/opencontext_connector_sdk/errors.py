class ConnectorError(Exception):
    """Base connector error."""


class ConnectorNotImplementedError(ConnectorError):
    """Raised when a connector tool is scaffolded but not implemented yet."""


class ConnectorExecutionError(ConnectorError):
    """A safe, stable connector error suitable for a transport response."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        details: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.details = details or {}

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
            "details": self.details,
        }
