from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from opencontext_connector_sdk import ConnectorExecutionError

VALUE_TYPES = {"reported", "observed", "estimated", "modeled"}
EMAIL_STATUSES = {"deliverable", "catch_all", "invalid", "unknown"}
NORMALIZATION_FIELDS = {
    "version",
    "source_title",
    "title_rule",
    "function_rule",
    "seniority_rule",
    "location_rule",
}


def normalize_person(
    item: dict[str, Any], *, provider: str, permitted_uses: tuple[str, ...]
) -> dict[str, Any]:
    return {
        **_governance(item, provider, permitted_uses),
        "name": _string(item.get("name")),
        "first_name": _string(item.get("first_name")),
        "last_name": _string(item.get("last_name")),
        "headline": _string(item.get("headline")),
        "summary": _string(item.get("summary")),
        "location": _string(item.get("location")),
        "employments": _objects(item.get("employments"), _employment),
        "skills": _strings(item.get("skills"), maximum=100),
        "normalization": _safe_mapping(item.get("normalization")),
    }


def normalize_company(
    item: dict[str, Any], *, provider: str, permitted_uses: tuple[str, ...]
) -> dict[str, Any]:
    employee_count = _integer(item.get("employee_count"))
    founded_year = _integer(item.get("founded_year"))
    return {
        **_governance(item, provider, permitted_uses),
        "name": _string(item.get("name")),
        "legal_name": _string(item.get("legal_name")),
        "domains": _strings(item.get("domains"), maximum=20),
        "description": _string(item.get("description")),
        "industries": _strings(item.get("industries"), maximum=50),
        "locations": _strings(item.get("locations"), maximum=50),
        "founded_year": founded_year,
        "company_type": _string(item.get("company_type")),
        "employee_count": employee_count,
        "employee_count_type": _string(item.get("employee_count_type")),
        "ticker": _string(item.get("ticker")),
    }


def normalize_post(
    item: dict[str, Any], *, provider: str, permitted_uses: tuple[str, ...]
) -> dict[str, Any]:
    engagement = item.get("engagement")
    safe_engagement: dict[str, int | None] = {}
    if isinstance(engagement, dict):
        for name in ("reaction_count", "comment_count", "repost_count"):
            safe_engagement[name] = _integer(engagement.get(name))
    return {
        **_governance(item, provider, permitted_uses),
        "author_record_id": _string(item.get("author_record_id")),
        "text": _string(item.get("text")),
        "published_at": _string(item.get("published_at")),
        "engagement": safe_engagement,
    }


def normalize_activity_match(
    item: dict[str, Any], *, provider: str, permitted_uses: tuple[str, ...]
) -> dict[str, Any]:
    person = normalize_person(item, provider=provider, permitted_uses=permitted_uses)
    matching_posts = item.get("matching_posts")
    if not isinstance(matching_posts, list) or not matching_posts:
        raise ConnectorExecutionError(
            "upstream_schema_changed",
            "Professional activity match is missing citable matching posts.",
        )
    person["matching_posts"] = [
        normalize_post(post, provider=provider, permitted_uses=permitted_uses)
        for post in matching_posts
        if isinstance(post, dict)
    ]
    if not person["matching_posts"]:
        raise ConnectorExecutionError(
            "upstream_schema_changed",
            "Professional activity match is missing citable matching posts.",
        )
    return person


def normalize_engager(
    item: dict[str, Any], *, provider: str, permitted_uses: tuple[str, ...]
) -> dict[str, Any]:
    engagement_type = item.get("engagement_type")
    if engagement_type not in {"reaction", "comment"}:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Professional engager has an invalid engagement type."
        )
    return {
        **_governance(item, provider, permitted_uses),
        "engagement_type": engagement_type,
        "reaction_type": _string(item.get("reaction_type")),
        "comment_text": _string(item.get("comment_text")),
        "name": _string(item.get("name")),
        "headline": _string(item.get("headline")),
        "title": _string(item.get("title")),
        "company_name": _string(item.get("company_name")),
        "location": _string(item.get("location")),
        "source_post_url": _url(item.get("source_post_url")),
    }


def normalize_business_contact(
    item: dict[str, Any], *, provider: str, permitted_uses: tuple[str, ...]
) -> dict[str, Any]:
    records = item.get("business_emails")
    business_emails: list[dict[str, str | None]] = []
    if isinstance(records, list):
        for record in records:
            if not isinstance(record, dict):
                continue
            email = record.get("email")
            status = record.get("status")
            if not isinstance(email, str) or "@" not in email:
                continue
            business_emails.append(
                {
                    "email": email,
                    "status": status if status in EMAIL_STATUSES else "unknown",
                }
            )
    return {
        **_governance(item, provider, permitted_uses),
        "business_emails": business_emails,
        "match_confidence": _number(item.get("match_confidence")),
    }


def normalize_headcount_history(
    item: dict[str, Any], *, provider: str, permitted_uses: tuple[str, ...]
) -> dict[str, Any]:
    return {
        **_governance(item, provider, permitted_uses),
        "company_name": _string(item.get("company_name")),
        "granularity": _string(item.get("granularity")) or "quarter",
        "points": _objects(item.get("points"), _headcount_point),
    }


def _governance(
    item: dict[str, Any], provider: str, permitted_uses: tuple[str, ...]
) -> dict[str, Any]:
    record_id = item.get("provider_record_id", item.get("id"))
    if not isinstance(record_id, str) or not record_id.strip():
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Professional provider record is missing its stable ID."
        )
    return {
        "provider": provider,
        "provider_record_id": record_id,
        "source_urls": _urls(item.get("source_urls")),
        "data_as_of": _string(item.get("data_as_of")),
        "retention_expires_at": _string(item.get("retention_expires_at")),
        "permitted_uses": list(permitted_uses),
    }


def _employment(value: dict[str, Any]) -> dict[str, Any]:
    return {
        "company_id": _string(value.get("company_id")),
        "company_name": _string(value.get("company_name")),
        "company_url": _url(value.get("company_url")),
        "title": _string(value.get("title")),
        "function": _string(value.get("function")),
        "seniority": _string(value.get("seniority")),
        "location": _string(value.get("location")),
        "started_at": _string(value.get("started_at")),
        "ended_at": _string(value.get("ended_at")),
        "current": value.get("current") if isinstance(value.get("current"), bool) else None,
    }


def _headcount_point(value: dict[str, Any]) -> dict[str, Any]:
    count = _integer(value.get("value"))
    value_type = value.get("value_type")
    if count is None or count < 0 or value_type not in VALUE_TYPES:
        raise ConnectorExecutionError(
            "upstream_schema_changed", "Professional headcount point is invalid."
        )
    confidence = value.get("confidence")
    return {
        "period_start": _string(value.get("period_start")),
        "period_end": _string(value.get("period_end")),
        "value": count,
        "value_type": value_type,
        "provider_metric": _string(value.get("provider_metric")),
        "methodology": _string(value.get("methodology")),
        "data_as_of": _string(value.get("data_as_of")),
        "confidence": float(confidence) if isinstance(confidence, (int, float)) else None,
    }


def _objects(
    value: Any, normalizer: Callable[[dict[str, Any]], dict[str, Any]]
) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [normalizer(item) for item in value if isinstance(item, dict)]


def _safe_mapping(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    return {
        key: item
        for key, item in value.items()
        if key in NORMALIZATION_FIELDS and isinstance(item, (str, int, float, bool, type(None)))
    }


def _strings(value: Any, *, maximum: int) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(item for item in value if isinstance(item, str) and item))[:maximum]


def _urls(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(url for item in value if (url := _url(item))))[:20]


def _url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return None
    return parsed._replace(fragment="").geturl()


def _string(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _integer(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)
