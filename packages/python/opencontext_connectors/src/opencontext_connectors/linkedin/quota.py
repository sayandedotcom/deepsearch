from opencontext_connector_sdk import ConnectorUsage, QuotaUsage, RateLimitObservation


def usage_for(
    *, requests: int, rate_limits: list[RateLimitObservation] | None = None
) -> ConnectorUsage:
    return ConnectorUsage(
        requests=requests,
        quota=[QuotaUsage("linkedin_api_requests", requests)] if requests else [],
        rate_limits=rate_limits or [],
    )
