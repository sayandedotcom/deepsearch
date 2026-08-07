from opencontext_connector_sdk import ConnectorUsage, QuotaUsage

from opencontext_connectors.shared.professional_data.providers import ProviderResponse


def usage_for(response: ProviderResponse, *, records_returned: int) -> ConnectorUsage:
    quota = [QuotaUsage("professional_records_returned", records_returned)]
    quota.extend(
        QuotaUsage(bucket, units)
        for bucket, units in sorted(response.quota.items())
        if isinstance(units, int) and units >= 0
    )
    return ConnectorUsage(
        requests=response.requests,
        quota=quota,
        rate_limits=response.rate_limits,
    )
