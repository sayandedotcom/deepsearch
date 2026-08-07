from collections.abc import Awaitable, Callable
from typing import Any

from opencontext_connector_sdk import (
    Connector,
    ConnectorExecutionError,
    ConnectorProvenance,
    ConnectorResult,
    ConnectorWarning,
    ToolContext,
)

from opencontext_connectors.linkedin.client import LinkedInClient, LinkedInResponse
from opencontext_connectors.linkedin.config import LinkedInConfig
from opencontext_connectors.linkedin.cursors import decode_cursor, encode_cursor
from opencontext_connectors.linkedin.identifiers import parse_organization_id
from opencontext_connectors.linkedin.manifest import manifest
from opencontext_connectors.linkedin.normalizers import (
    normalize_authorization,
    normalize_identity,
    normalize_organization,
)
from opencontext_connectors.linkedin.oauth import (
    LinkedInTokenProvider,
    StaticLinkedInTokenProvider,
)
from opencontext_connectors.linkedin.quota import usage_for


class LinkedInConnector(Connector):
    def __init__(
        self,
        config: LinkedInConfig | None = None,
        client: LinkedInClient | None = None,
        token_provider: LinkedInTokenProvider | None = None,
    ) -> None:
        self.config = config or LinkedInConfig.from_env()
        provider = token_provider or StaticLinkedInTokenProvider(self.config)
        self.client = client or LinkedInClient(self.config, provider)

    def manifest(self):  # type intentionally inferred for SDK compatibility
        return manifest(
            self.config.access_mode,
            enable_community_management=(
                self.config.community_enabled and self.config.community_management_approved
            ),
        )

    async def close(self) -> None:
        await self.client.close()

    async def execute(
        self, tool: str, arguments: dict[str, Any], context: ToolContext | None = None
    ) -> ConnectorResult:
        if not isinstance(arguments, dict):
            raise ConnectorExecutionError("invalid_input", "Tool arguments must be an object.")
        handlers: dict[
            str, Callable[[dict[str, Any], ToolContext | None], Awaitable[ConnectorResult]]
        ] = {
            "linkedin_get_me": self._get_me,
            "linkedin_list_administered_organizations": self._list_administered_organizations,
            "linkedin_get_organization": self._get_organization,
        }
        handler = handlers.get(tool)
        if handler is None:
            raise ConnectorExecutionError("invalid_input", f"Unknown LinkedIn tool: {tool}.")
        return await handler(arguments, context)

    async def _get_me(
        self, args: dict[str, Any], context: ToolContext | None
    ) -> ConnectorResult:
        if args:
            raise ConnectorExecutionError("invalid_input", "linkedin_get_me takes no arguments.")
        self.config.validate()
        self._check_purpose(context, "identity")
        response = await self.client.get(
            "v2/userinfo", operation="userinfo", versioned=False
        )
        return self._result(
            "linkedin_get_me",
            [normalize_identity(response.payload)],
            [response],
            purpose="identity",
        )

    async def _list_administered_organizations(
        self, args: dict[str, Any], context: ToolContext | None
    ) -> ConnectorResult:
        self.config.validate(community=True)
        self._check_purpose(context, "page_management")
        limit = _limit(args)
        filters = {"limit": limit, "organizations": self.config.allowed_organization_ids}
        start = 0
        cursor = args.get("cursor")
        if cursor is not None:
            if not isinstance(cursor, str) or not cursor:
                raise ConnectorExecutionError("invalid_input", "cursor must be a string.")
            start = decode_cursor(
                cursor,
                "linkedin_list_administered_organizations",
                filters,
                secret=self.config.cursor_secret or "",
            )
        response = await self._organization_acls(start=start, count=limit)
        elements = _elements(response.payload)
        items = self._allowed_authorizations(elements)
        next_start = _next_start(response.payload, start=start, count=limit, returned=len(elements))
        next_cursor = None
        if next_start is not None:
            next_cursor = encode_cursor(
                "linkedin_list_administered_organizations",
                next_start,
                filters,
                secret=self.config.cursor_secret or "",
                ttl_seconds=self.config.cursor_ttl_seconds,
            )
        warnings: list[ConnectorWarning] = []
        filtered = len(elements) - len(items)
        if filtered:
            warnings.append(
                ConnectorWarning(
                    "organization_filtered",
                    f"Filtered {filtered} non-approved or non-allowlisted organization roles.",
                )
            )
        return self._result(
            "linkedin_list_administered_organizations",
            items,
            [response],
            purpose="page_management",
            next_cursor=next_cursor,
            warnings=warnings,
        )

    async def _get_organization(
        self, args: dict[str, Any], context: ToolContext | None
    ) -> ConnectorResult:
        self.config.validate(community=True)
        self._check_purpose(context, "page_management")
        organization_id = parse_organization_id(_string(args, "organization_ref"))
        if organization_id not in self.config.allowed_organization_ids:
            raise ConnectorExecutionError(
                "organization_not_authorized", "LinkedIn organization is not allowlisted."
            )
        acl_response = await self._organization_acls(start=0, count=100)
        authorizations = self._allowed_authorizations(_elements(acl_response.payload))
        if organization_id not in {item["organization_id"] for item in authorizations}:
            raise ConnectorExecutionError(
                "organization_not_authorized",
                "Authenticated member has no approved role for this organization.",
            )
        organization_response = await self.client.get(
            f"rest/organizations/{organization_id}",
            operation="organization_lookup",
        )
        return self._result(
            "linkedin_get_organization",
            [normalize_organization(organization_response.payload, organization_id)],
            [acl_response, organization_response],
            purpose="page_management",
        )

    async def _organization_acls(self, *, start: int, count: int) -> LinkedInResponse:
        return await self.client.get(
            "rest/organizationAcls",
            operation="organization_acl_lookup",
            finder=True,
            q="roleAssignee",
            state="APPROVED",
            start=start,
            count=count,
        )

    def _allowed_authorizations(
        self, elements: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        allowed = set(self.config.allowed_organization_ids)
        normalized = [normalize_authorization(item) for item in elements]
        return [
            item
            for item in normalized
            if item is not None and item["organization_id"] in allowed
        ]

    def _result(
        self,
        tool: str,
        items: list[dict[str, Any]],
        responses: list[LinkedInResponse],
        *,
        purpose: str,
        next_cursor: str | None = None,
        warnings: list[ConnectorWarning] | None = None,
    ) -> ConnectorResult:
        requests = sum(response.requests for response in responses)
        rate_limits = [
            response.rate_limit
            for response in responses
            if response.rate_limit is not None
        ]
        return ConnectorResult(
            connector="linkedin",
            tool=tool,
            items=items,
            next_cursor=next_cursor,
            has_more=next_cursor is not None,
            warnings=warnings or [],
            provenance=ConnectorProvenance(
                provider="linkedin_api", access_mode=self.config.access_mode
            ),
            usage=usage_for(requests=requests, rate_limits=rate_limits),
            execution={"records_returned": len(items), "purpose": purpose},
        )

    @staticmethod
    def _check_purpose(context: ToolContext | None, expected: str) -> None:
        if context and context.purpose and context.purpose != expected:
            raise ConnectorExecutionError(
                "purpose_not_permitted", f"LinkedIn tool requires the {expected} purpose."
            )
        if context and context.allowed_purposes and expected not in context.allowed_purposes:
            raise ConnectorExecutionError(
                "purpose_not_permitted", "Workspace policy does not permit this LinkedIn purpose."
            )


def _elements(payload: dict[str, Any]) -> list[dict[str, Any]]:
    elements = payload.get("elements", [])
    if not isinstance(elements, list) or not all(isinstance(item, dict) for item in elements):
        raise ConnectorExecutionError(
            "upstream_schema_changed", "LinkedIn response is missing valid elements."
        )
    return elements


def _next_start(
    payload: dict[str, Any], *, start: int, count: int, returned: int
) -> int | None:
    paging = payload.get("paging")
    if not isinstance(paging, dict):
        return start + count if returned == count else None
    total = paging.get("total")
    candidate = start + count
    if isinstance(total, int):
        return candidate if candidate < total else None
    links = paging.get("links")
    if isinstance(links, list) and any(
        isinstance(link, dict) and link.get("rel") == "next" for link in links
    ):
        return candidate
    return candidate if returned == count else None


def _limit(args: dict[str, Any]) -> int:
    value = args.get("limit", 10)
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise ConnectorExecutionError("invalid_input", "limit must be between 1 and 100.")
    return value


def _string(args: dict[str, Any], name: str) -> str:
    value = args.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ConnectorExecutionError("invalid_input", f"{name} is required.")
    return value.strip()
