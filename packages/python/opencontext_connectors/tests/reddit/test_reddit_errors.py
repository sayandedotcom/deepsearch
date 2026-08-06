from opencontext_connectors.reddit.errors import provider_error
from opencontext_connectors.reddit.rate_limits import parse_rate_limit


def test_provider_error_mapping() -> None:
    assert provider_error(401, {}).code == "credential_invalid"
    assert provider_error(403, {}).code == "permission_denied"
    assert provider_error(404, {}).code == "not_found"
    assert provider_error(429, {}).code == "rate_limited"
    assert provider_error(503, {}).code == "upstream_unavailable"


def test_rate_limit_header_parsing() -> None:
    observation = parse_rate_limit(
        {
            "x-ratelimit-used": "1.5",
            "x-ratelimit-remaining": "98.5",
            "x-ratelimit-reset": "60",
        },
        "reddit_search_posts",
    )

    assert observation is not None
    assert observation.used == 1.5
    assert observation.remaining == 98.5
    assert observation.reset_after_seconds == 60
