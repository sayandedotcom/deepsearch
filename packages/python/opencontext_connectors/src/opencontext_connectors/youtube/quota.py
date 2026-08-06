from opencontext_connector_sdk import ConnectorUsage, QuotaUsage


def usage_for(*operations: str) -> ConnectorUsage:
    buckets: dict[str, int] = {}
    for operation in operations:
        bucket = "search_queries" if operation == "search.list" else "general"
        buckets[bucket] = buckets.get(bucket, 0) + 1
    return ConnectorUsage(
        requests=len(operations),
        quota=[QuotaUsage(bucket=bucket, units=units) for bucket, units in buckets.items()],
    )
