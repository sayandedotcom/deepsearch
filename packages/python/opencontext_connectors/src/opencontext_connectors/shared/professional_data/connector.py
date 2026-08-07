from collections.abc import Awaitable, Callable
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlparse

from opencontext_connector_sdk import (
    Connector,
    ConnectorExecutionError,
    ConnectorProvenance,
    ConnectorResult,
    ToolContext,
)

from opencontext_connectors.shared.professional_data.config import ProfessionalConfig
from opencontext_connectors.shared.professional_data.cursors import decode_cursor, encode_cursor
from opencontext_connectors.shared.professional_data.identifiers import (
    normalize_domain,
    parse_company_ref,
    parse_person_ref,
)
from opencontext_connectors.shared.professional_data.manifest import manifest
from opencontext_connectors.shared.professional_data.normalizers import (
    normalize_activity_match,
    normalize_business_contact,
    normalize_company,
    normalize_engager,
    normalize_headcount_history,
    normalize_person,
    normalize_post,
)
from opencontext_connectors.shared.professional_data.providers import (
    ProfessionalDataProvider,
    ProviderResponse,
)
from opencontext_connectors.shared.professional_data.quota import usage_for

Normalizer = Callable[..., dict[str, Any]]
PageCall = Callable[[dict[str, Any], str | None, int], Awaitable[ProviderResponse]]


class ProfessionalConnector(Connector):
    def __init__(
        self,
        config: ProfessionalConfig,
        provider: ProfessionalDataProvider | None = None,
    ) -> None:
        self.config = config
        self.provider = provider

    def manifest(self):  # type intentionally inferred for SDK compatibility
        capabilities = self.config.capabilities
        if self.provider is not None:
            capabilities &= self.provider.capabilities
        return manifest(capabilities)

    async def close(self) -> None:
        if self.provider is not None:
            await self.provider.close()

    async def execute(
        self, tool: str, arguments: dict[str, Any], context: ToolContext | None = None
    ) -> ConnectorResult:
        self.config.validate()
        provider = self._provider()
        if not isinstance(arguments, dict):
            raise ConnectorExecutionError("invalid_input", "Tool arguments must be an object.")
        purpose, policy_version = self._purpose(context)
        handlers: dict[str, Callable[[dict[str, Any], str, str], Awaitable[ConnectorResult]]] = {
            "professional_search_people": self._search_people,
            "professional_get_person": self._get_person,
            "professional_get_people": self._get_people,
            "professional_search_companies": self._search_companies,
            "professional_get_company": self._get_company,
            "professional_get_companies": self._get_companies,
            "professional_list_company_people": self._list_company_people,
            "professional_list_person_posts": self._list_person_posts,
            "professional_search_people_by_activity": self._search_people_by_activity,
            "professional_get_post_engagers": self._get_post_engagers,
            "professional_get_business_contacts": self._get_business_contacts,
            "professional_refresh_people": self._refresh_people,
            "professional_get_company_headcount_history": self._get_company_headcount_history,
            "professional_get_companies_headcount_history": (self._get_companies_headcount_history),
        }
        handler = handlers.get(tool)
        if handler is None:
            raise ConnectorExecutionError("invalid_input", f"Unknown professional tool: {tool}.")
        capability = _tool_capability(tool)
        if capability not in self.config.capabilities or capability not in provider.capabilities:
            raise ConnectorExecutionError(
                "capability_unavailable", f"Professional capability {capability} is unavailable."
            )
        return await handler(arguments, purpose, policy_version)

    async def _search_people(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        filters = _people_filters(args)

        async def call(filters: dict[str, Any], cursor: str | None, limit: int) -> ProviderResponse:
            return await self._provider().search_people(filters, cursor=cursor, limit=limit)

        return await self._page(
            "professional_search_people",
            args,
            purpose,
            policy_version,
            filters,
            normalize_person,
            call,
        )

    async def _get_person(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        ref = parse_person_ref(_string(args, "person_ref"))
        response = await self._provider().get_people([ref], self._provider_budget(args))
        if not response.items:
            raise ConnectorExecutionError("not_found", "Professional person was not found.")
        return self._result(
            "professional_get_person",
            response,
            [self._normalize(normalize_person, response.items[0])],
            purpose,
            policy_version,
        )

    async def _get_people(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        refs = _refs(args, "person_refs", parse_person_ref)
        response = await self._provider().get_people(refs, self._provider_budget(args))
        return self._result(
            "professional_get_people",
            response,
            [self._normalize(normalize_person, item) for item in response.items],
            purpose,
            policy_version,
        )

    async def _search_companies(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        filters = _company_filters(args)

        async def call(filters: dict[str, Any], cursor: str | None, limit: int) -> ProviderResponse:
            return await self._provider().search_companies(filters, cursor=cursor, limit=limit)

        return await self._page(
            "professional_search_companies",
            args,
            purpose,
            policy_version,
            filters,
            normalize_company,
            call,
        )

    async def _get_company(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        ref = parse_company_ref(_string(args, "company_ref"))
        response = await self._provider().get_companies([ref], self._provider_budget(args))
        if not response.items:
            raise ConnectorExecutionError("not_found", "Professional company was not found.")
        return self._result(
            "professional_get_company",
            response,
            [self._normalize(normalize_company, response.items[0])],
            purpose,
            policy_version,
        )

    async def _get_companies(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        refs = _refs(args, "company_refs", parse_company_ref)
        response = await self._provider().get_companies(refs, self._provider_budget(args))
        return self._result(
            "professional_get_companies",
            response,
            [self._normalize(normalize_company, item) for item in response.items],
            purpose,
            policy_version,
        )

    async def _list_company_people(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        company_ref = parse_company_ref(_string(args, "company_ref"))
        filters = _people_filters(args)

        async def call(filters: dict[str, Any], cursor: str | None, limit: int) -> ProviderResponse:
            return await self._provider().list_company_people(
                company_ref, filters, cursor=cursor, limit=limit
            )

        return await self._page(
            "professional_list_company_people",
            args,
            purpose,
            policy_version,
            {**filters, "company_ref": company_ref},
            normalize_person,
            call,
        )

    async def _list_person_posts(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        person_ref = parse_person_ref(_string(args, "person_ref"))
        filters = _select_strings(args, ("query", "since", "until"))

        async def call(filters: dict[str, Any], cursor: str | None, limit: int) -> ProviderResponse:
            return await self._provider().list_person_posts(
                person_ref, filters, cursor=cursor, limit=limit
            )

        return await self._page(
            "professional_list_person_posts",
            args,
            purpose,
            policy_version,
            {**filters, "person_ref": person_ref},
            normalize_post,
            call,
        )

    async def _search_people_by_activity(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        activity_query = _string(args, "activity_query", max_length=512)
        filters = {
            **_people_filters(args),
            **_select_strings(args, ("activity_since", "activity_until")),
            "activity_query": activity_query,
            "minimum_matching_posts": _integer(args, "minimum_matching_posts", 1, 25, 1),
        }

        async def call(filters: dict[str, Any], cursor: str | None, limit: int) -> ProviderResponse:
            return await self._provider().search_people_by_activity(
                filters, cursor=cursor, limit=limit
            )

        return await self._page(
            "professional_search_people_by_activity",
            args,
            purpose,
            policy_version,
            filters,
            normalize_activity_match,
            call,
        )

    async def _get_company_headcount_history(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        return await self._headcount(
            "professional_get_company_headcount_history",
            [parse_company_ref(_string(args, "company_ref"))],
            args,
            purpose,
            policy_version,
        )

    async def _get_post_engagers(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        post_url = _https_url(_string(args, "post_url"), "post_url")
        include_reactors = _boolean(args, "include_reactors", True)
        include_comments = _boolean(args, "include_comments", True)
        max_reactors = _integer(args, "max_reactors", 0, 100, 100)
        max_comments = _integer(args, "max_comments", 0, 100, 50)
        if not include_reactors and not include_comments:
            raise ConnectorExecutionError(
                "invalid_input", "At least one engagement type must be requested."
            )
        if (include_reactors and max_reactors == 0) or (include_comments and max_comments == 0):
            raise ConnectorExecutionError(
                "invalid_input", "An enabled engagement type requires a positive limit."
            )
        options = {
            "include_reactors": include_reactors,
            "include_comments": include_comments,
            "max_reactors": max_reactors if include_reactors else 0,
            "max_comments": max_comments if include_comments else 0,
            "max_provider_credits": _credit_ceiling(args, self.config.default_max_provider_credits),
        }
        response = await self._provider().get_post_engagers(post_url, options)
        return self._result(
            "professional_get_post_engagers",
            response,
            [self._normalize(normalize_engager, item) for item in response.items],
            purpose,
            policy_version,
        )

    async def _get_business_contacts(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        refs = _refs(args, "person_refs", parse_person_ref)
        response = await self._provider().get_business_contacts(
            refs,
            {
                "max_provider_credits": _credit_ceiling(
                    args, self.config.default_max_provider_credits
                )
            },
        )
        return self._result(
            "professional_get_business_contacts",
            response,
            [self._normalize(normalize_business_contact, item) for item in response.items],
            purpose,
            policy_version,
        )

    async def _refresh_people(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        refs = _refs(args, "person_refs", parse_person_ref)
        response = await self._provider().refresh_people(
            refs,
            {
                "max_provider_credits": _credit_ceiling(
                    args, self.config.default_max_provider_credits
                )
            },
        )
        return self._result(
            "professional_refresh_people",
            response,
            [self._normalize(normalize_person, item) for item in response.items],
            purpose,
            policy_version,
        )

    async def _get_companies_headcount_history(
        self, args: dict[str, Any], purpose: str, policy_version: str
    ) -> ConnectorResult:
        return await self._headcount(
            "professional_get_companies_headcount_history",
            _refs(args, "company_refs", parse_company_ref),
            args,
            purpose,
            policy_version,
        )

    async def _headcount(
        self,
        tool: str,
        refs: list[str],
        args: dict[str, Any],
        purpose: str,
        policy_version: str,
    ) -> ConnectorResult:
        filters = {
            **_select_strings(args, ("start_date", "end_date")),
            "granularity": _enum(args, "granularity", {"month", "quarter"}, "quarter"),
            "max_periods": _integer(args, "max_periods", 1, 20, 8),
            "max_cost_usd": _cost_ceiling(args, self.config.default_max_cost_usd),
            "max_provider_credits": _credit_ceiling(args, self.config.default_max_provider_credits),
        }
        response = await self._provider().get_company_headcount_history(refs, filters)
        return self._result(
            tool,
            response,
            [self._normalize(normalize_headcount_history, item) for item in response.items],
            purpose,
            policy_version,
        )

    async def _page(
        self,
        tool: str,
        args: dict[str, Any],
        purpose: str,
        policy_version: str,
        filters: dict[str, Any],
        normalizer: Normalizer,
        call: PageCall,
    ) -> ConnectorResult:
        limit = _integer(args, "limit", 1, 25, 10)
        cost = _cost_ceiling(args, self.config.default_max_cost_usd)
        credits = _credit_ceiling(args, self.config.default_max_provider_credits)
        call_filters = {
            **filters,
            "max_cost_usd": cost,
            "max_provider_credits": credits,
        }
        bound = {**call_filters, "limit": limit, "purpose": purpose}
        cursor = args.get("cursor")
        provider_cursor = None
        if cursor is not None:
            if not isinstance(cursor, str) or not cursor:
                raise ConnectorExecutionError("invalid_input", "cursor must be a string.")
            provider_cursor = decode_cursor(
                cursor,
                tool,
                bound,
                provider=self.config.provider_id or "",
                policy_version=policy_version,
                secret=self.config.cursor_secret or "",
            )
        response = await call(call_filters, provider_cursor, limit)
        next_cursor = None
        if response.next_cursor:
            next_cursor = encode_cursor(
                tool,
                response.next_cursor,
                bound,
                provider=self.config.provider_id or "",
                policy_version=policy_version,
                secret=self.config.cursor_secret or "",
                ttl_seconds=self.config.cursor_ttl_seconds,
            )
        items = [self._normalize(normalizer, item) for item in response.items]
        return self._result(
            tool,
            response,
            items,
            purpose,
            policy_version,
            next_cursor=next_cursor,
        )

    def _result(
        self,
        tool: str,
        response: ProviderResponse,
        items: list[dict[str, Any]],
        purpose: str,
        policy_version: str,
        *,
        next_cursor: str | None = None,
    ) -> ConnectorResult:
        execution: dict[str, Any] = {
            "records_returned": len(items),
            "records_evaluated": len(items),
            "purpose": purpose,
            "policy_version": policy_version,
        }
        if self.config.api_version:
            execution["provider_api_version"] = self.config.api_version
        if isinstance(response.total_estimate, int) and response.total_estimate >= 0:
            execution["provider_total_estimate"] = response.total_estimate
        return ConnectorResult(
            connector="professional",
            tool=tool,
            items=items,
            next_cursor=next_cursor,
            has_more=next_cursor is not None,
            missing_ids=response.missing_ids,
            warnings=response.warnings,
            provenance=ConnectorProvenance(
                provider=self.config.provider_id or "unknown",
                access_mode=self.config.access_mode,
            ),
            usage=usage_for(response, records_returned=len(items)),
            execution=execution,
        )

    def _normalize(self, normalizer: Normalizer, item: dict[str, Any]) -> dict[str, Any]:
        return normalizer(
            item,
            provider=self.config.provider_id or "unknown",
            permitted_uses=self.config.allowed_purposes,
        )

    def _provider_budget(self, args: dict[str, Any]) -> dict[str, str | None]:
        return {
            "max_provider_credits": _credit_ceiling(args, self.config.default_max_provider_credits)
        }

    def _provider(self) -> ProfessionalDataProvider:
        if self.provider is None:
            raise ConnectorExecutionError(
                "capability_unavailable",
                "No reviewed professional-data provider adapter is installed.",
            )
        if self.provider.provider_id != self.config.provider_id:
            raise ConnectorExecutionError(
                "provider_contract_disabled",
                "Configured professional provider does not match the installed adapter.",
            )
        return self.provider

    def _purpose(self, context: ToolContext | None) -> tuple[str, str]:
        purpose = context.purpose if context and context.purpose else self.config.default_purpose
        if not purpose or purpose not in self.config.allowed_purposes:
            raise ConnectorExecutionError(
                "purpose_not_permitted", "A reviewed professional-data purpose is required."
            )
        if context and context.allowed_purposes and purpose not in context.allowed_purposes:
            raise ConnectorExecutionError(
                "purpose_not_permitted", "Workspace policy does not permit this purpose."
            )
        policy_version = (
            context.policy_version
            if context and context.policy_version
            else self.config.contract_review_id or ""
        )
        return purpose, policy_version


def _tool_capability(tool: str) -> str:
    mapping = {
        "professional_search_people": "people_search",
        "professional_get_person": "person_lookup",
        "professional_get_people": "person_batch_lookup",
        "professional_search_companies": "company_search",
        "professional_get_company": "company_lookup",
        "professional_get_companies": "company_batch_lookup",
        "professional_list_company_people": "company_people",
        "professional_list_person_posts": "person_posts",
        "professional_search_people_by_activity": "people_activity_search",
        "professional_get_post_engagers": "post_engagers",
        "professional_get_business_contacts": "business_contact",
        "professional_refresh_people": "live_profile_refresh",
        "professional_get_company_headcount_history": "company_headcount_history",
        "professional_get_companies_headcount_history": "company_headcount_history",
    }
    return mapping[tool]


def _people_filters(args: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {
        **_select_strings(args, ("query",)),
        "current_role_only": _boolean(args, "current_role_only", True),
        "title_match": _enum(args, "title_match", {"exact", "contains"}, "contains"),
    }
    for name in (
        "company_refs",
        "titles",
        "functions",
        "seniorities",
        "locations",
        "skills",
        "keywords",
    ):
        result[name] = _string_list(args, name)
    result["company_domains"] = [
        normalize_domain(value) for value in _string_list(args, "company_domains")
    ]
    return result


def _company_filters(args: dict[str, Any]) -> dict[str, Any]:
    minimum = _optional_integer(args, "employee_count_min", 0)
    maximum = _optional_integer(args, "employee_count_max", 0)
    if minimum is not None and maximum is not None and minimum > maximum:
        raise ConnectorExecutionError(
            "invalid_input", "employee_count_min must not exceed employee_count_max."
        )
    domain = args.get("domain")
    return {
        **_select_strings(args, ("query",)),
        "domain": normalize_domain(domain) if isinstance(domain, str) else None,
        "industries": _string_list(args, "industries"),
        "locations": _string_list(args, "locations"),
        "company_types": _string_list(args, "company_types"),
        "employee_count_min": minimum,
        "employee_count_max": maximum,
    }


def _refs(args: dict[str, Any], name: str, parser: Callable[[str], str]) -> list[str]:
    value = args.get(name)
    if not isinstance(value, list) or not value or not all(isinstance(item, str) for item in value):
        raise ConnectorExecutionError("invalid_input", f"{name} must be a non-empty array.")
    refs = list(dict.fromkeys(parser(item) for item in value))
    if len(refs) > 25:
        raise ConnectorExecutionError("invalid_input", f"{name} allows at most 25 unique values.")
    return refs


def _string(args: dict[str, Any], name: str, *, max_length: int = 2048) -> str:
    value = args.get(name)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > max_length:
        raise ConnectorExecutionError("invalid_input", f"{name} is required.")
    return value.strip()


def _select_strings(args: dict[str, Any], names: tuple[str, ...]) -> dict[str, str | None]:
    result: dict[str, str | None] = {}
    for name in names:
        value = args.get(name)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ConnectorExecutionError("invalid_input", f"{name} must be a non-empty string.")
        result[name] = value.strip() if isinstance(value, str) else None
    return result


def _string_list(args: dict[str, Any], name: str) -> list[str]:
    value = args.get(name, [])
    if not isinstance(value, list) or not all(
        isinstance(item, str) and item.strip() for item in value
    ):
        raise ConnectorExecutionError("invalid_input", f"{name} must be an array of strings.")
    if len(value) > 50:
        raise ConnectorExecutionError("invalid_input", f"{name} allows at most 50 values.")
    return list(dict.fromkeys(item.strip() for item in value))


def _integer(args: dict[str, Any], name: str, minimum: int, maximum: int, default: int) -> int:
    value = args.get(name, default)
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ConnectorExecutionError(
            "invalid_input", f"{name} must be between {minimum} and {maximum}."
        )
    return value


def _optional_integer(args: dict[str, Any], name: str, minimum: int) -> int | None:
    value = args.get(name)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ConnectorExecutionError("invalid_input", f"{name} is invalid.")
    return value


def _boolean(args: dict[str, Any], name: str, default: bool) -> bool:
    value = args.get(name, default)
    if not isinstance(value, bool):
        raise ConnectorExecutionError("invalid_input", f"{name} must be a boolean.")
    return value


def _enum(args: dict[str, Any], name: str, allowed: set[str], default: str) -> str:
    value = args.get(name, default)
    if value not in allowed:
        raise ConnectorExecutionError("invalid_input", f"Unsupported {name}.")
    return value


def _cost_ceiling(args: dict[str, Any], default: Decimal | None) -> str | None:
    value = args.get("max_cost_usd")
    if value is None:
        return str(default) if default is not None else None
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError("invalid_input", "max_cost_usd must be a decimal string.")
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ConnectorExecutionError(
            "invalid_input", "max_cost_usd must be a decimal string."
        ) from exc
    if parsed < 0:
        raise ConnectorExecutionError("invalid_input", "max_cost_usd must not be negative.")
    return str(parsed)


def _credit_ceiling(args: dict[str, Any], default: Decimal | None) -> str | None:
    value = args.get("max_provider_credits")
    if value is None:
        return str(default) if default is not None else None
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError(
            "invalid_input", "max_provider_credits must be a decimal string."
        )
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ConnectorExecutionError(
            "invalid_input", "max_provider_credits must be a decimal string."
        ) from exc
    if parsed < 0:
        raise ConnectorExecutionError("invalid_input", "max_provider_credits must not be negative.")
    if default is not None:
        parsed = min(parsed, default)
    return str(parsed)


def _https_url(value: str, name: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ConnectorExecutionError("invalid_input", f"{name} must be a valid HTTPS URL.")
    return parsed._replace(fragment="").geturl()
