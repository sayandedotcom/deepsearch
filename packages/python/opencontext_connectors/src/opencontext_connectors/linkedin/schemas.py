from typing import Any, TypedDict


class LinkedInMemberIdentity(TypedDict, total=False):
    subject: str
    name: str | None
    given_name: str | None
    family_name: str | None
    picture: str | None
    locale: str | None
    email: str | None
    email_verified: bool | None


class LinkedInOrganizationAuthorization(TypedDict, total=False):
    organization_id: str
    organization_urn: str
    role: str | None
    state: str
    role_assignee: str | None


class LinkedInOrganization(TypedDict, total=False):
    id: str
    urn: str
    name: str | None
    localized_name: str | None
    vanity_name: str | None
    website: str | None
    description: str | None
    organization_type: str | None
    industries: list[str]
    locations: list[dict[str, Any]]
    logo: dict[str, Any]
