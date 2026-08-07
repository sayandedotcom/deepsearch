from typing import Any

from opencontext_connector_sdk import ConnectorManifest, ConnectorTool

from opencontext_connectors.shared.professional_data.config import ALL_CAPABILITIES


def _schema(
    properties: dict[str, dict[str, Any]], required: list[str] | None = None
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": False,
    }


def _page() -> dict[str, dict[str, Any]]:
    return {
        "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 10},
        "cursor": {"type": ["string", "null"]},
        "max_cost_usd": {"type": ["string", "null"], "pattern": r"^\d+(\.\d{1,6})?$"},
        "max_provider_credits": {
            "type": ["string", "null"],
            "pattern": r"^\d+(\.\d{1,3})?$",
        },
    }


def _people_filters() -> dict[str, dict[str, Any]]:
    strings = {"type": "array", "items": {"type": "string", "minLength": 1}, "maxItems": 50}
    return {
        "query": {"type": ["string", "null"], "maxLength": 512},
        "company_refs": strings,
        "company_domains": strings,
        "titles": strings,
        "title_match": {"type": "string", "enum": ["exact", "contains"], "default": "contains"},
        "functions": strings,
        "seniorities": strings,
        "locations": strings,
        "skills": strings,
        "keywords": strings,
        "current_role_only": {"type": "boolean", "default": True},
    }


def _company_filters() -> dict[str, dict[str, Any]]:
    strings = {"type": "array", "items": {"type": "string", "minLength": 1}, "maxItems": 50}
    return {
        "query": {"type": ["string", "null"], "maxLength": 512},
        "domain": {"type": ["string", "null"]},
        "industries": strings,
        "locations": strings,
        "employee_count_min": {"type": ["integer", "null"], "minimum": 0},
        "employee_count_max": {"type": ["integer", "null"], "minimum": 0},
        "company_types": strings,
    }


def _tool(name: str, description: str, capability: str, schema: dict[str, Any]) -> ConnectorTool:
    return ConnectorTool(
        name=name,
        description=description,
        required_capability=capability,
        input_schema=schema,
    )


def manifest(capabilities: frozenset[str] = ALL_CAPABILITIES) -> ConnectorManifest:
    candidates = [
        _tool(
            "professional_search_people",
            "Search licensed professional records using structured filters.",
            "people_search",
            _schema({**_people_filters(), **_page()}),
        ),
        _tool(
            "professional_get_person",
            "Resolve one licensed professional record by provider ID or supported URL.",
            "person_lookup",
            _schema(
                {
                    "person_ref": {"type": "string", "minLength": 1},
                    "max_provider_credits": {
                        "type": ["string", "null"],
                        "pattern": r"^\d+(\.\d{1,3})?$",
                    },
                },
                ["person_ref"],
            ),
        ),
        _tool(
            "professional_get_people",
            "Resolve up to 25 licensed professional records while preserving request order.",
            "person_batch_lookup",
            _schema(
                {
                    "person_refs": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 1,
                        "maxItems": 25,
                    },
                    "max_provider_credits": {
                        "type": ["string", "null"],
                        "pattern": r"^\d+(\.\d{1,3})?$",
                    },
                },
                ["person_refs"],
            ),
        ),
        _tool(
            "professional_search_companies",
            "Search licensed company records using structured filters.",
            "company_search",
            _schema({**_company_filters(), **_page()}),
        ),
        _tool(
            "professional_get_company",
            "Resolve one licensed company record by provider ID, domain, or supported URL.",
            "company_lookup",
            _schema(
                {
                    "company_ref": {"type": "string", "minLength": 1},
                    "max_provider_credits": {
                        "type": ["string", "null"],
                        "pattern": r"^\d+(\.\d{1,3})?$",
                    },
                },
                ["company_ref"],
            ),
        ),
        _tool(
            "professional_get_companies",
            "Resolve up to 25 licensed company records while preserving request order.",
            "company_batch_lookup",
            _schema(
                {
                    "company_refs": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 1,
                        "maxItems": 25,
                    },
                    "max_provider_credits": {
                        "type": ["string", "null"],
                        "pattern": r"^\d+(\.\d{1,3})?$",
                    },
                },
                ["company_refs"],
            ),
        ),
        _tool(
            "professional_list_company_people",
            "List one page of licensed people associated with a company.",
            "company_people",
            _schema(
                {
                    "company_ref": {"type": "string", "minLength": 1},
                    **_people_filters(),
                    **_page(),
                },
                ["company_ref"],
            ),
        ),
        _tool(
            "professional_list_person_posts",
            "Retrieve one licensed page of recent attributable professional posts.",
            "person_posts",
            _schema(
                {
                    "person_ref": {"type": "string", "minLength": 1},
                    "query": {"type": ["string", "null"], "maxLength": 512},
                    "since": {"type": ["string", "null"], "format": "date-time"},
                    "until": {"type": ["string", "null"], "format": "date-time"},
                    **_page(),
                },
                ["person_ref"],
            ),
        ),
        _tool(
            "professional_search_people_by_activity",
            "Search licensed people with citable matching professional activity.",
            "people_activity_search",
            _schema(
                {
                    **_people_filters(),
                    "activity_query": {"type": "string", "minLength": 1, "maxLength": 512},
                    "activity_since": {"type": ["string", "null"], "format": "date-time"},
                    "activity_until": {"type": ["string", "null"], "format": "date-time"},
                    "minimum_matching_posts": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 25,
                        "default": 1,
                    },
                    **_page(),
                },
                ["activity_query"],
            ),
        ),
        _tool(
            "professional_get_post_engagers",
            "Retrieve licensed public reactors and/or commenters for one attributable post.",
            "post_engagers",
            _schema(
                {
                    "post_url": {"type": "string", "format": "uri", "minLength": 1},
                    "include_reactors": {"type": "boolean", "default": True},
                    "include_comments": {"type": "boolean", "default": True},
                    "max_reactors": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                        "default": 100,
                    },
                    "max_comments": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": 100,
                        "default": 50,
                    },
                    "max_provider_credits": {
                        "type": ["string", "null"],
                        "pattern": r"^\d+(\.\d{1,3})?$",
                    },
                },
                ["post_url"],
            ),
        ),
        _tool(
            "professional_get_business_contacts",
            "Retrieve licensed business-email records for up to 25 professional profiles.",
            "business_contact",
            _schema(
                {
                    "person_refs": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 1,
                        "maxItems": 25,
                    },
                    "max_provider_credits": {
                        "type": ["string", "null"],
                        "pattern": r"^\d+(\.\d{1,3})?$",
                    },
                },
                ["person_refs"],
            ),
        ),
        _tool(
            "professional_refresh_people",
            "Refresh up to 25 licensed professional profiles through a provider's live path.",
            "live_profile_refresh",
            _schema(
                {
                    "person_refs": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 1,
                        "maxItems": 25,
                    },
                    "max_provider_credits": {
                        "type": ["string", "null"],
                        "pattern": r"^\d+(\.\d{1,3})?$",
                    },
                },
                ["person_refs"],
            ),
        ),
        _tool(
            "professional_get_company_headcount_history",
            "Retrieve one licensed company headcount history series.",
            "company_headcount_history",
            _headcount_schema(single=True),
        ),
        _tool(
            "professional_get_companies_headcount_history",
            "Retrieve licensed headcount history for up to 25 companies.",
            "company_headcount_history",
            _headcount_schema(single=False),
        ),
    ]
    return ConnectorManifest(
        id="professional",
        name="Professional Data",
        category="licensed_professional_profiles_companies",
        description="Search separately licensed professional and company data.",
        compliance_notes=(
            "This is not LinkedIn's official API. Tools require a reviewed provider contract, "
            "purpose controls, real provider attribution, and source-specific retention."
        ),
        tools=[tool for tool in candidates if tool.required_capability in capabilities],
    )


def _headcount_schema(*, single: bool) -> dict[str, Any]:
    ref_property: dict[str, Any]
    required: list[str]
    if single:
        ref_property = {"company_ref": {"type": "string", "minLength": 1}}
        required = ["company_ref"]
    else:
        ref_property = {
            "company_refs": {
                "type": "array",
                "items": {"type": "string", "minLength": 1},
                "minItems": 1,
                "maxItems": 25,
            }
        }
        required = ["company_refs"]
    return _schema(
        {
            **ref_property,
            "start_date": {"type": ["string", "null"], "format": "date"},
            "end_date": {"type": ["string", "null"], "format": "date"},
            "granularity": {"type": "string", "enum": ["month", "quarter"], "default": "quarter"},
            "max_periods": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8},
            "max_cost_usd": {"type": ["string", "null"], "pattern": r"^\d+(\.\d{1,6})?$"},
            "max_provider_credits": {
                "type": ["string", "null"],
                "pattern": r"^\d+(\.\d{1,3})?$",
            },
        },
        required,
    )
