from opencontext_connector_sdk import ConnectorUsage, QuotaUsage, RateLimitObservation


def usage_for(
    *,
    data_requests: int,
    oauth_requests: int = 0,
    rate_limit: RateLimitObservation | None = None,
) -> ConnectorUsage:
    quota: list[QuotaUsage] = []
    if data_requests:
        quota.append(QuotaUsage("reddit_data_api_requests", data_requests))
    if oauth_requests:
        quota.append(QuotaUsage("reddit_oauth_token_requests", oauth_requests))
    return ConnectorUsage(
        requests=data_requests + oauth_requests,
        quota=quota,
        rate_limits=[rate_limit] if rate_limit else [],
    )
