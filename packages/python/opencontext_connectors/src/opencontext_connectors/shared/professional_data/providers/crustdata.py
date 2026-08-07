from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from opencontext_connector_sdk import (
    ConnectorExecutionError,
    ConnectorWarning,
    RateLimitObservation,
)

from opencontext_connectors.shared.professional_data.config import (
    CORE_CAPABILITIES,
    ProfessionalConfig,
)
from opencontext_connectors.shared.professional_data.providers.base import (
    ProfessionalDataProvider,
    ProviderResponse,
)
from opencontext_connectors.shared.professional_data.providers.crustdata_client import (
    CrustdataClient,
)

CRUSTDATA_CAPABILITIES = CORE_CAPABILITIES | frozenset(
    {
        "person_posts",
        "people_activity_search",
        "post_engagers",
        "business_contact",
        "live_profile_refresh",
    }
)
PERSON_FIELDS = [
    "basic_profile",
    "professional_network",
    "social_handles",
    "experience",
    "education",
    "skills",
]
COMPANY_FIELDS = [
    "basic_info",
    "headcount",
    "locations",
    "taxonomy",
    "revenue",
    "social_profiles",
]


class CrustdataProvider(ProfessionalDataProvider):
    provider_id = "crustdata"
    capabilities = CRUSTDATA_CAPABILITIES

    def __init__(
        self,
        config: ProfessionalConfig,
        client: CrustdataClient | None = None,
    ) -> None:
        self.config = config
        self.client = client or CrustdataClient(config)

    async def close(self) -> None:
        await self.client.close()

    async def search_people(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        condition = _person_conditions(filters)
        _require_filter(condition, "person")
        _reject_usd_budget(filters)
        _enforce_credit_ceiling(filters, Decimal("0.03") * limit)
        payload: dict[str, Any] = {
            "filters": condition,
            "fields": ["basic_profile", "experience", "contact", "social_handles"],
            "sorts": [{"field": "crustdata_person_id", "order": "asc"}],
            "limit": limit,
        }
        if cursor:
            payload["cursor"] = cursor
        body, headers = await self.client.post("/person/search", payload)
        data = _object(body, "Person Search")
        profiles = _object_list(data.get("profiles"), "Person Search profiles")
        return self._response(
            "/person/search",
            headers,
            [_person(item) for item in profiles],
            next_cursor=_optional_string(data.get("next_cursor")),
            total_estimate=_optional_int(data.get("total_count")),
            credit_millis=30 * len(profiles),
        )

    async def get_people(
        self, refs: list[str], options: dict[str, Any] | None = None
    ) -> ProviderResponse:
        url_refs = [ref for ref in refs if _is_profile_url(ref, "/in/")]
        id_refs = [ref for ref in refs if ref.isdigit()]
        unsupported = [ref for ref in refs if ref not in url_refs and ref not in id_refs]
        _enforce_credit_ceiling(
            options or {}, Decimal(len(url_refs)) + Decimal("0.03") * len(id_refs)
        )
        resolved: dict[str, dict[str, Any]] = {}
        missing = list(unsupported)
        responses: list[ProviderResponse] = []

        if url_refs:
            body, headers = await self.client.post(
                "/person/enrich",
                {"professional_network_profile_urls": url_refs, "fields": PERSON_FIELDS},
            )
            envelopes = _object_list(body, "Person Enrich response")
            matches, absent = _person_envelopes(envelopes)
            resolved.update(matches)
            missing.extend(absent)
            responses.append(
                self._response(
                    "/person/enrich",
                    headers,
                    list(matches.values()),
                    credit_millis=1000 * len(matches),
                )
            )

        if id_refs:
            body, headers = await self.client.post(
                "/person/search",
                {
                    "filters": {
                        "field": "crustdata_person_id",
                        "type": "in",
                        "value": [int(ref) for ref in id_refs],
                    },
                    "fields": ["basic_profile", "experience", "contact", "social_handles"],
                    "limit": len(id_refs),
                },
            )
            profiles = _object_list(_object(body, "Person Search").get("profiles"), "profiles")
            mapped = {str(item.get("crustdata_person_id")): _person(item) for item in profiles}
            resolved.update(mapped)
            missing.extend(ref for ref in id_refs if ref not in mapped)
            responses.append(
                self._response(
                    "/person/search",
                    headers,
                    list(mapped.values()),
                    credit_millis=30 * len(mapped),
                )
            )
        return _merge(responses, [resolved[ref] for ref in refs if ref in resolved], missing)

    async def refresh_people(
        self, person_refs: list[str], options: dict[str, Any]
    ) -> ProviderResponse:
        if not all(_is_profile_url(ref, "/in/") for ref in person_refs):
            raise ConnectorExecutionError(
                "invalid_input",
                "Crustdata live profile refresh requires professional profile URLs.",
            )
        _enforce_credit_ceiling(options, Decimal(7) * len(person_refs))
        body, headers = await self.client.post(
            "/person/enrich",
            {
                "professional_network_profile_urls": person_refs,
                "fields": PERSON_FIELDS,
                "force_fetch": True,
                "enrich_realtime": True,
            },
        )
        matches, missing = _person_envelopes(_object_list(body, "Person Enrich response"))
        return self._response(
            "/person/enrich",
            headers,
            [matches[ref] for ref in person_refs if ref in matches],
            missing_ids=missing,
            credit_millis=7000 * len(matches),
        )

    async def search_companies(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        condition = _company_conditions(filters)
        _require_filter(condition, "company")
        _reject_usd_budget(filters)
        _enforce_credit_ceiling(filters, Decimal("0.03") * limit)
        payload: dict[str, Any] = {
            "filters": condition,
            "fields": COMPANY_FIELDS,
            "sorts": [{"field": "crustdata_company_id", "order": "asc"}],
            "limit": limit,
        }
        if cursor:
            payload["cursor"] = cursor
        body, headers = await self.client.post("/company/search", payload)
        data = _object(body, "Company Search")
        companies = _object_list(data.get("companies"), "Company Search companies")
        return self._response(
            "/company/search",
            headers,
            [_company(item) for item in companies],
            next_cursor=_optional_string(data.get("next_cursor")),
            total_estimate=_optional_int(data.get("total_count")),
            credit_millis=30 * len(companies),
        )

    async def get_companies(
        self, refs: list[str], options: dict[str, Any] | None = None
    ) -> ProviderResponse:
        _enforce_credit_ceiling(options or {}, Decimal(2) * len(refs))
        groups: dict[str, list[Any]] = defaultdict(list)
        original: dict[tuple[str, str], str] = {}
        for ref in refs:
            if _is_profile_url(ref, "/company/"):
                kind, value = "professional_network_profile_urls", ref
            elif _looks_like_domain(ref):
                kind, value = "domains", ref
            elif ref.isdigit():
                kind, value = "crustdata_company_ids", int(ref)
            else:
                kind, value = "names", ref
            groups[kind].append(value)
            original[(kind, str(value))] = ref

        resolved: dict[str, dict[str, Any]] = {}
        missing: list[str] = []
        responses: list[ProviderResponse] = []
        for kind, values in groups.items():
            payload = {kind: values, "fields": COMPANY_FIELDS}
            if kind == "domains":
                payload["exact_match"] = True
            body, headers = await self.client.post("/company/enrich", payload)
            envelopes = _object_list(body, "Company Enrich response")
            matched_count = 0
            for envelope in envelopes:
                matched_on = str(envelope.get("matched_on"))
                ref = original.get((kind, matched_on), matched_on)
                match = _best_match(envelope, "company_data")
                if match is None:
                    missing.append(ref)
                    continue
                resolved[ref] = _company(match)
                matched_count += 1
            responses.append(
                self._response(
                    "/company/enrich",
                    headers,
                    [],
                    credit_millis=2000 * matched_count,
                )
            )
        return _merge(responses, [resolved[ref] for ref in refs if ref in resolved], missing)

    async def list_company_people(
        self,
        company_ref: str,
        filters: dict[str, Any],
        *,
        cursor: str | None,
        limit: int,
    ) -> ProviderResponse:
        company_condition = _company_person_condition(
            company_ref, current_only=bool(filters.get("current_role_only", True))
        )
        extra = _person_conditions(filters)
        condition = _and([company_condition, extra] if extra else [company_condition])
        _reject_usd_budget(filters)
        _enforce_credit_ceiling(filters, Decimal("0.03") * limit)
        payload: dict[str, Any] = {
            "filters": condition,
            "fields": ["basic_profile", "experience", "contact", "social_handles"],
            "sorts": [{"field": "crustdata_person_id", "order": "asc"}],
            "limit": limit,
        }
        if cursor:
            payload["cursor"] = cursor
        body, headers = await self.client.post("/person/search", payload)
        data = _object(body, "Person Search")
        profiles = _object_list(data.get("profiles"), "Person Search profiles")
        return self._response(
            "/person/search",
            headers,
            [_person(item) for item in profiles],
            next_cursor=_optional_string(data.get("next_cursor")),
            total_estimate=_optional_int(data.get("total_count")),
            credit_millis=30 * len(profiles),
        )

    async def list_person_posts(
        self,
        person_ref: str,
        filters: dict[str, Any],
        *,
        cursor: str | None,
        limit: int,
    ) -> ProviderResponse:
        if cursor:
            raise ConnectorExecutionError(
                "invalid_cursor", "Crustdata social-post search does not expose a cursor."
            )
        if not _is_profile_url(person_ref, "/in/"):
            raise ConnectorExecutionError(
                "invalid_input", "Crustdata post lookup requires a professional profile URL."
            )
        _reject_usd_budget(filters)
        _enforce_credit_ceiling(filters, Decimal(limit))
        payload: dict[str, Any] = {
            "limit": limit,
            "filters": [{"field": "MEMBER", "value": [person_ref]}],
        }
        if filters.get("query"):
            payload["keyword"] = filters["query"]
        date_posted = _date_posted(filters.get("since"))
        if date_posted:
            payload["date_posted"] = date_posted
        body, headers = await self.client.post(
            "/social_post/professional_network/search/live", payload
        )
        posts = _top_level_items(body, "Social Post Search", "posts")
        posts = _filter_post_dates(posts, filters.get("since"), filters.get("until"))
        return self._response(
            "/social_post/professional_network/search/live",
            headers,
            [_post(item) for item in posts],
            credit_millis=1000 * len(posts),
        )

    async def search_people_by_activity(
        self, filters: dict[str, Any], *, cursor: str | None, limit: int
    ) -> ProviderResponse:
        if cursor:
            raise ConnectorExecutionError(
                "invalid_cursor", "Crustdata social-post search does not expose a cursor."
            )
        _reject_usd_budget(filters)
        _enforce_credit_ceiling(filters, Decimal(limit))
        payload: dict[str, Any] = {
            "keyword": filters["activity_query"],
            "limit": limit,
        }
        social_filters = _activity_filters(filters)
        if social_filters:
            payload["filters"] = social_filters
        date_posted = _date_posted(filters.get("activity_since"))
        if date_posted:
            payload["date_posted"] = date_posted
        body, headers = await self.client.post(
            "/social_post/professional_network/search/live", payload
        )
        posts = _top_level_items(body, "Social Post Search", "posts")
        posts = _filter_post_dates(
            posts, filters.get("activity_since"), filters.get("activity_until")
        )
        minimum = int(filters.get("minimum_matching_posts", 1))
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for post in posts:
            author_ref = _author_profile_url(post)
            if author_ref:
                grouped[author_ref].append(post)
        items = [
            _activity_person(ref, matching)
            for ref, matching in grouped.items()
            if len(matching) >= minimum
        ]
        return self._response(
            "/social_post/professional_network/search/live",
            headers,
            items,
            credit_millis=1000 * len(posts),
            total_estimate=len(posts),
        )

    async def get_post_engagers(self, post_url: str, options: dict[str, Any]) -> ProviderResponse:
        include_reactors = bool(options.get("include_reactors"))
        include_comments = bool(options.get("include_comments"))
        estimated = Decimal(10 if include_reactors and include_comments else 5)
        _enforce_credit_ceiling(options, estimated)
        fields = []
        if include_reactors:
            fields.append("reactors")
        if include_comments:
            fields.append("comments")
        payload = {
            "social_post_url": post_url,
            "fields": ",".join(fields),
            "max_reactors": int(options.get("max_reactors", 0)),
            "max_comments": int(options.get("max_comments", 0)),
        }
        body, headers = await self.client.post(
            "/social_post/professional_network/enrich/live", payload
        )
        posts = _top_level_items(body, "Social Post Enrich", "posts")
        items: list[dict[str, Any]] = []
        for post in posts:
            if include_reactors:
                items.extend(_reactor(item, post_url) for item in _safe_objects(post, "reactors"))
            if include_comments:
                items.extend(_commenter(item, post_url) for item in _safe_objects(post, "comments"))
        items = [item for item in items if item.get("id")]
        return self._response(
            "/social_post/professional_network/enrich/live",
            headers,
            items,
            credit_millis=int(estimated * 1000),
        )

    async def get_business_contacts(
        self, person_refs: list[str], options: dict[str, Any]
    ) -> ProviderResponse:
        if not all(_is_profile_url(ref, "/in/") for ref in person_refs):
            raise ConnectorExecutionError(
                "invalid_input",
                "Crustdata contact enrichment requires professional profile URLs.",
            )
        _enforce_credit_ceiling(options, Decimal(len(person_refs)))
        body, headers = await self.client.post(
            "/person/contact/enrich",
            {
                "professional_network_profile_urls": person_refs,
                "fields": ["contact.business_emails"],
            },
        )
        envelopes = _object_list(body, "Person Contact Enrich response")
        items: list[dict[str, Any]] = []
        missing: list[str] = []
        for envelope in envelopes:
            matched_on = _optional_string(envelope.get("matched_on")) or ""
            match = _best_match(envelope, "person_data")
            if match is None:
                missing.append(matched_on)
                continue
            contact = match.get("contact") if isinstance(match.get("contact"), dict) else {}
            items.append(
                {
                    "id": matched_on,
                    "source_urls": [matched_on],
                    "business_emails": contact.get("business_emails", []),
                    "match_confidence": _best_confidence(envelope),
                    "data_as_of": _now(),
                }
            )
        return self._response(
            "/person/contact/enrich",
            headers,
            items,
            missing_ids=missing,
            credit_millis=1000 * len(items),
        )

    def _response(
        self,
        operation: str,
        headers: dict[str, str],
        items: list[dict[str, Any]],
        *,
        next_cursor: str | None = None,
        missing_ids: list[str] | None = None,
        credit_millis: int = 0,
        total_estimate: int | None = None,
    ) -> ProviderResponse:
        return ProviderResponse(
            items=items,
            next_cursor=next_cursor,
            missing_ids=missing_ids or [],
            quota={"crustdata_estimated_credit_millis": credit_millis},
            rate_limits=[_rate_limit(operation, headers)],
            total_estimate=total_estimate,
        )


def _person_conditions(filters: dict[str, Any]) -> dict[str, Any] | None:
    current = bool(filters.get("current_role_only", True))
    prefix = "experience.employment_details.current" if current else "experience.employment_details"
    conditions: list[dict[str, Any]] = []
    query = filters.get("query")
    if query:
        conditions.append(
            _or(
                [
                    {"field": "basic_profile.name", "type": "(.)", "value": query},
                    {"field": "basic_profile.headline", "type": "(.)", "value": query},
                    {"field": "basic_profile.summary", "type": "(.)", "value": query},
                ]
            )
        )
    titles = filters.get("titles") or []
    if titles:
        operator = "[.]" if filters.get("title_match") == "exact" else "(.)"
        conditions.append(
            _or(
                [{"field": f"{prefix}.title", "type": operator, "value": value} for value in titles]
            )
        )
    _append_in(conditions, f"{prefix}.function_category", filters.get("functions"))
    _append_in(conditions, f"{prefix}.seniority_level", filters.get("seniorities"))
    company_refs = filters.get("company_refs") or []
    if company_refs:
        conditions.append(
            _or([_company_person_condition(value, current_only=current) for value in company_refs])
        )
    domains = filters.get("company_domains") or []
    if domains:
        conditions.append(
            {"field": f"{prefix}.company_website_domain", "type": "in", "value": domains}
        )
    locations = filters.get("locations") or []
    if locations:
        conditions.append(
            _or(
                [
                    {
                        "field": "professional_network.location.raw",
                        "type": "(.)",
                        "value": value,
                    }
                    for value in locations
                ]
            )
        )
    skills = filters.get("skills") or []
    if skills:
        conditions.append(
            _or(
                [
                    {
                        "field": "skills.professional_network_skills",
                        "type": "(.)",
                        "value": value,
                    }
                    for value in skills
                ]
            )
        )
    keywords = filters.get("keywords") or []
    if keywords:
        conditions.append(
            _or(
                [
                    {"field": "basic_profile.headline", "type": "(.)", "value": value}
                    for value in keywords
                ]
            )
        )
    return _and(conditions) if conditions else None


def _company_conditions(filters: dict[str, Any]) -> dict[str, Any] | None:
    conditions: list[dict[str, Any]] = []
    if filters.get("query"):
        conditions.append(
            {"field": "basic_info.name", "type": "contains", "value": filters["query"]}
        )
    if filters.get("domain"):
        conditions.append(
            {"field": "basic_info.primary_domain", "type": "=", "value": filters["domain"]}
        )
    _append_in(conditions, "taxonomy.professional_network_industry", filters.get("industries"))
    _append_in(conditions, "locations.country", filters.get("locations"))
    _append_in(conditions, "basic_info.company_type", filters.get("company_types"))
    if filters.get("employee_count_min") is not None:
        conditions.append(
            {"field": "headcount.total", "type": "=>", "value": filters["employee_count_min"]}
        )
    if filters.get("employee_count_max") is not None:
        conditions.append(
            {"field": "headcount.total", "type": "=<", "value": filters["employee_count_max"]}
        )
    return _and(conditions) if conditions else None


def _company_person_condition(ref: str, *, current_only: bool = True) -> dict[str, Any]:
    if _is_profile_url(ref, "/company/"):
        if not current_only:
            return _or(
                [
                    {
                        "field": f"experience.employment_details.{period}.company_professional_network_profile_url",
                        "type": "=",
                        "value": ref,
                    }
                    for period in ("current", "past")
                ]
            )
        return {
            "field": "experience.employment_details.current.company_professional_network_profile_url",
            "type": "=",
            "value": ref,
        }
    prefix = (
        "experience.employment_details.current" if current_only else "experience.employment_details"
    )
    if _looks_like_domain(ref):
        return {"field": f"{prefix}.company_website_domain", "type": "=", "value": ref}
    if ref.isdigit():
        return {"field": f"{prefix}.company_id", "type": "=", "value": int(ref)}
    return {"field": f"{prefix}.company_name", "type": "[.]", "value": ref}


def _activity_filters(filters: dict[str, Any]) -> list[dict[str, Any]]:
    unsupported = [
        name
        for name in (
            "query",
            "company_refs",
            "company_domains",
            "functions",
            "seniorities",
            "locations",
            "skills",
            "keywords",
        )
        if filters.get(name)
    ]
    if unsupported:
        raise ConnectorExecutionError(
            "capability_unavailable",
            "Crustdata activity search cannot enforce all requested people filters.",
            details={"unsupported_filters": unsupported},
        )
    result: list[dict[str, Any]] = []
    if filters.get("titles"):
        result.append({"field": "AUTHOR_TITLE", "value": filters["titles"]})
    return result


def _person(item: dict[str, Any]) -> dict[str, Any]:
    basic = item.get("basic_profile") if isinstance(item.get("basic_profile"), dict) else {}
    social = item.get("social_handles") if isinstance(item.get("social_handles"), dict) else {}
    network = (
        item.get("professional_network")
        if isinstance(item.get("professional_network"), dict)
        else {}
    )
    experience = item.get("experience") if isinstance(item.get("experience"), dict) else {}
    details = experience.get("employment_details")
    details = details if isinstance(details, dict) else {}
    source_url = _nested_string(social, "professional_network_identifier", "profile_url")
    location = _location(basic.get("location")) or _location(network.get("location"))
    skills = item.get("skills") if isinstance(item.get("skills"), dict) else {}
    return {
        "id": str(item.get("crustdata_person_id") or source_url or ""),
        "source_urls": [source_url] if source_url else [],
        "name": basic.get("name"),
        "first_name": basic.get("first_name"),
        "last_name": basic.get("last_name"),
        "headline": basic.get("headline") or basic.get("current_title"),
        "summary": basic.get("summary"),
        "location": location,
        "employments": [
            _employment(role, current=current)
            for current, roles in ((True, details.get("current")), (False, details.get("past")))
            for role in (roles if isinstance(roles, list) else [])
            if isinstance(role, dict)
        ],
        "skills": skills.get("professional_network_skills", []),
        "data_as_of": item.get("updated_at") or basic.get("last_updated"),
    }


def _employment(role: dict[str, Any], *, current: bool) -> dict[str, Any]:
    return {
        "company_id": str(role.get("crustdata_company_id") or role.get("company_id") or ""),
        "company_name": role.get("name") or role.get("company_name"),
        "company_url": role.get("company_professional_network_profile_url"),
        "title": role.get("title"),
        "function": role.get("function_category"),
        "seniority": role.get("seniority_level"),
        "location": role.get("location"),
        "started_at": role.get("start_date"),
        "ended_at": role.get("end_date"),
        "current": current,
    }


def _company(item: dict[str, Any]) -> dict[str, Any]:
    basic = item.get("basic_info") if isinstance(item.get("basic_info"), dict) else {}
    headcount = item.get("headcount") if isinstance(item.get("headcount"), dict) else {}
    taxonomy = item.get("taxonomy") if isinstance(item.get("taxonomy"), dict) else {}
    locations = item.get("locations") if isinstance(item.get("locations"), dict) else {}
    revenue = item.get("revenue") if isinstance(item.get("revenue"), dict) else {}
    market = revenue.get("public_markets")
    market = market if isinstance(market, dict) else {}
    profile_url = basic.get("professional_network_url")
    domains = basic.get("all_domains") if isinstance(basic.get("all_domains"), list) else []
    if basic.get("primary_domain"):
        domains = [basic["primary_domain"], *domains]
    location_values = [
        value
        for value in (
            locations.get("headquarters"),
            locations.get("city"),
            locations.get("country"),
        )
        if isinstance(value, str) and value
    ]
    industries = taxonomy.get("professional_network_industries")
    if not isinstance(industries, list):
        industries = [taxonomy.get("professional_network_industry")]
    return {
        "id": str(
            item.get("crustdata_company_id") or profile_url or basic.get("primary_domain") or ""
        ),
        "source_urls": [profile_url] if isinstance(profile_url, str) else [],
        "name": basic.get("name"),
        "legal_name": basic.get("legal_name"),
        "domains": domains,
        "description": basic.get("description"),
        "industries": [value for value in industries if isinstance(value, str)],
        "locations": location_values,
        "founded_year": basic.get("year_founded"),
        "company_type": basic.get("company_type"),
        "employee_count": headcount.get("total"),
        "employee_count_type": "provider_value",
        "ticker": market.get("ticker") or market.get("symbol"),
        "data_as_of": item.get("updated_at") or item.get("indexed_at"),
    }


def _post(item: dict[str, Any]) -> dict[str, Any]:
    source_url = _optional_string(item.get("share_url")) or _optional_string(item.get("url"))
    author_ref = _author_profile_url(item)
    return {
        "id": str(item.get("uid") or item.get("id") or source_url or ""),
        "source_urls": [source_url] if source_url else [],
        "author_record_id": author_ref or _optional_string(item.get("author_name")),
        "text": item.get("text") or item.get("content"),
        "published_at": item.get("date_posted")
        or item.get("published_at")
        or item.get("created_at"),
        "engagement": {
            "reaction_count": item.get("total_reactions") or item.get("reaction_count"),
            "comment_count": item.get("total_comments") or item.get("comment_count"),
            "repost_count": item.get("total_reposts") or item.get("repost_count"),
        },
        "data_as_of": _now(),
    }


def _activity_person(ref: str, posts: list[dict[str, Any]]) -> dict[str, Any]:
    first = posts[0]
    author = first.get("author") if isinstance(first.get("author"), dict) else {}
    return {
        "id": ref,
        "source_urls": [ref],
        "name": author.get("name") or first.get("author_name"),
        "headline": author.get("headline") or first.get("author_headline"),
        "location": author.get("location") or first.get("author_location"),
        "employments": [],
        "skills": [],
        "matching_posts": [_post(item) for item in posts],
        "data_as_of": _now(),
    }


def _reactor(item: dict[str, Any], post_url: str) -> dict[str, Any]:
    profile_url = _first_string(item, "profile_url", "professional_network_profile_url")
    return {
        "id": profile_url or "",
        "source_urls": [profile_url, post_url] if profile_url else [post_url],
        "engagement_type": "reaction",
        "reaction_type": item.get("reaction_type"),
        "name": item.get("name"),
        "headline": item.get("headline"),
        "title": item.get("title"),
        "company_name": item.get("company_name") or item.get("employer"),
        "location": item.get("location"),
        "source_post_url": post_url,
        "data_as_of": _now(),
    }


def _commenter(item: dict[str, Any], post_url: str) -> dict[str, Any]:
    profile_url = _first_string(
        item, "commenter_profile_url", "profile_url", "professional_network_profile_url"
    )
    return {
        "id": profile_url or "",
        "source_urls": [profile_url, post_url] if profile_url else [post_url],
        "engagement_type": "comment",
        "comment_text": item.get("comment_text") or item.get("text"),
        "name": item.get("name") or item.get("commenter_name"),
        "headline": item.get("headline"),
        "title": item.get("title"),
        "company_name": item.get("company_name") or item.get("employer"),
        "location": item.get("location"),
        "source_post_url": post_url,
        "data_as_of": _now(),
    }


def _person_envelopes(
    envelopes: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[str]]:
    matches: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for envelope in envelopes:
        matched_on = _optional_string(envelope.get("matched_on")) or ""
        match = _best_match(envelope, "person_data")
        if match is None:
            missing.append(matched_on)
        else:
            matches[matched_on] = _person(match)
    return matches, missing


def _best_match(envelope: dict[str, Any], data_key: str) -> dict[str, Any] | None:
    matches = envelope.get("matches")
    if not isinstance(matches, list):
        return None
    candidates = [item for item in matches if isinstance(item, dict)]
    candidates.sort(key=lambda item: _confidence(item), reverse=True)
    for candidate in candidates:
        data = candidate.get(data_key)
        if isinstance(data, dict):
            return data
    return None


def _best_confidence(envelope: dict[str, Any]) -> float | None:
    matches = envelope.get("matches")
    if not isinstance(matches, list):
        return None
    values = [_confidence(item) for item in matches if isinstance(item, dict)]
    return max(values) if values else None


def _confidence(item: dict[str, Any]) -> float:
    value = item.get("confidence_score")
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.0


def _merge(
    responses: list[ProviderResponse],
    items: list[dict[str, Any]],
    missing_ids: list[str],
) -> ProviderResponse:
    quota: dict[str, int] = defaultdict(int)
    rates: list[RateLimitObservation] = []
    warnings: list[ConnectorWarning] = []
    for response in responses:
        for bucket, units in response.quota.items():
            quota[bucket] += units
        rates.extend(response.rate_limits)
        warnings.extend(response.warnings)
    return ProviderResponse(
        items=items,
        missing_ids=list(dict.fromkeys(value for value in missing_ids if value)),
        warnings=warnings,
        requests=sum(response.requests for response in responses),
        quota=dict(quota),
        rate_limits=rates,
    )


def _enforce_credit_ceiling(options: dict[str, Any], estimated: Decimal) -> None:
    value = options.get("max_provider_credits")
    if value is None:
        raise ConnectorExecutionError(
            "cost_limit_exceeded",
            "Crustdata requests require max_provider_credits or a deployment default.",
            details={"estimated_credits": str(estimated)},
        )
    try:
        ceiling = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ConnectorExecutionError(
            "invalid_input", "max_provider_credits must be a decimal."
        ) from exc
    if estimated > ceiling:
        raise ConnectorExecutionError(
            "cost_limit_exceeded",
            "The Crustdata request could exceed the provider-credit ceiling.",
            details={"estimated_credits": str(estimated), "credit_ceiling": str(ceiling)},
        )


def _reject_usd_budget(options: dict[str, Any]) -> None:
    if options.get("max_cost_usd") is not None:
        raise ConnectorExecutionError(
            "capability_unavailable",
            "Crustdata budgeting uses max_provider_credits; USD conversion is not configured.",
        )


def _rate_limit(operation: str, headers: dict[str, str]) -> RateLimitObservation:
    limit = _optional_float(headers.get("x-ratelimit-limit"))
    remaining = _optional_float(headers.get("x-ratelimit-remaining"))
    used = limit - remaining if limit is not None and remaining is not None else None
    return RateLimitObservation(
        operation=operation,
        used=used,
        remaining=remaining,
        reset_after_seconds=_optional_float(headers.get("x-ratelimit-reset")),
    )


def _require_filter(condition: dict[str, Any] | None, entity: str) -> None:
    if condition is None:
        raise ConnectorExecutionError(
            "invalid_input", f"Crustdata {entity} search requires at least one filter."
        )


def _and(conditions: list[dict[str, Any]]) -> dict[str, Any]:
    if len(conditions) == 1:
        return conditions[0]
    return {"op": "and", "conditions": conditions}


def _or(conditions: list[dict[str, Any]]) -> dict[str, Any]:
    if len(conditions) == 1:
        return conditions[0]
    return {"op": "or", "conditions": conditions}


def _append_in(conditions: list[dict[str, Any]], field: str, values: Any) -> None:
    if isinstance(values, list) and values:
        conditions.append({"field": field, "type": "in", "value": values})


def _object(value: Any, operation: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConnectorExecutionError(
            "upstream_schema_changed", f"Crustdata {operation} returned an invalid object."
        )
    return value


def _object_list(value: Any, operation: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ConnectorExecutionError(
            "upstream_schema_changed", f"Crustdata {operation} returned an invalid list."
        )
    return value


def _top_level_items(value: Any, operation: str, key: str) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return _object_list(value, operation)
    data = _object(value, operation)
    return _object_list(data.get(key, []), operation)


def _safe_objects(value: dict[str, Any], key: str) -> list[dict[str, Any]]:
    items = value.get(key)
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def _author_profile_url(post: dict[str, Any]) -> str | None:
    author = post.get("author") if isinstance(post.get("author"), dict) else {}
    return _first_string(
        author,
        "profile_url",
        "professional_network_profile_url",
    ) or _first_string(
        post,
        "author_profile_url",
        "author_professional_network_profile_url",
        "member_profile_url",
    )


def _filter_post_dates(posts: list[dict[str, Any]], since: Any, until: Any) -> list[dict[str, Any]]:
    since_dt = _parse_datetime(since)
    until_dt = _parse_datetime(until)
    if since_dt is None and until_dt is None:
        return posts
    filtered: list[dict[str, Any]] = []
    for post in posts:
        published = _parse_datetime(
            post.get("date_posted") or post.get("published_at") or post.get("created_at")
        )
        if published is None:
            continue
        if since_dt and published < since_dt:
            continue
        if until_dt and published > until_dt:
            continue
        filtered.append(post)
    return filtered


def _date_posted(since: Any) -> str | None:
    parsed = _parse_datetime(since)
    if parsed is None:
        return None
    days = max((datetime.now(timezone.utc) - parsed).days, 0)
    if days <= 7:
        return "past-week"
    if days <= 31:
        return "past-month"
    if days <= 93:
        return "past-quarter"
    return None


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _location(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return _first_string(value, "full_location", "raw", "name")
    return None


def _nested_string(value: dict[str, Any], key: str, nested: str) -> str | None:
    child = value.get(key)
    return _optional_string(child.get(nested)) if isinstance(child, dict) else None


def _first_string(value: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        item = _optional_string(value.get(key))
        if item:
            return item
    return None


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _optional_int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _optional_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _is_profile_url(value: str, path: str) -> bool:
    return value.startswith("https://") and path in value


def _looks_like_domain(value: str) -> bool:
    return "." in value and "/" not in value and " " not in value


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
