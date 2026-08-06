from decimal import Decimal

from opencontext_connector_sdk import ConnectorUsage, QuotaUsage

from opencontext_connectors.x.config import XConfig


def estimate_cost(config: XConfig, *, posts: int = 0, users: int = 0, lists: int = 0) -> Decimal:
    return (
        config.post_read_cost_usd * posts
        + config.user_read_cost_usd * users
        + config.list_read_cost_usd * lists
    )


def usage_for(
    config: XConfig,
    *,
    requests: int,
    posts: int = 0,
    users: int = 0,
    lists: int = 0,
) -> ConnectorUsage:
    quota: list[QuotaUsage] = []
    if posts:
        quota.append(QuotaUsage("x_post_reads", posts))
    if users:
        quota.append(QuotaUsage("x_user_reads", users))
    if lists:
        quota.append(QuotaUsage("x_list_reads", lists))
    micros = int(
        (estimate_cost(config, posts=posts, users=users, lists=lists) * 1_000_000).to_integral_value()
    )
    if micros:
        quota.append(QuotaUsage("estimated_cost_micros_usd", micros))
    return ConnectorUsage(requests=requests, quota=quota)
