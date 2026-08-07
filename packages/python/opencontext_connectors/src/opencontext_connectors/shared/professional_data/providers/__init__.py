from opencontext_connector_sdk import ConnectorExecutionError

from opencontext_connectors.shared.professional_data.config import ProfessionalConfig
from opencontext_connectors.shared.professional_data.providers.base import (
    ProfessionalDataProvider,
    ProviderResponse,
)
from opencontext_connectors.shared.professional_data.providers.crustdata import CrustdataProvider


def create_provider(config: ProfessionalConfig) -> ProfessionalDataProvider:
    if config.provider_id == "crustdata":
        if not config.api_key:
            raise ConnectorExecutionError(
                "credential_missing",
                "A Crustdata API key is required.",
            )
        return CrustdataProvider(config)
    raise ConnectorExecutionError(
        "capability_unavailable",
        f"No installed adapter supports professional provider {config.provider_id!r}.",
    )


__all__ = [
    "CrustdataProvider",
    "ProfessionalDataProvider",
    "ProviderResponse",
    "create_provider",
]
