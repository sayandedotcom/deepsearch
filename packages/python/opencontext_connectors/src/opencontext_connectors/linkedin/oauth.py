from opencontext_connector_sdk import ConnectorExecutionError

from opencontext_connectors.linkedin.config import LinkedInConfig


class LinkedInTokenProvider:
    async def access_token(self) -> str:
        raise NotImplementedError


class StaticLinkedInTokenProvider(LinkedInTokenProvider):
    def __init__(self, config: LinkedInConfig) -> None:
        self.config = config

    async def access_token(self) -> str:
        if not self.config.allow_static_token or not self.config.access_token:
            raise ConnectorExecutionError(
                "credential_missing",
                "An injected member token is required; static tokens are local-development only.",
            )
        return self.config.access_token
