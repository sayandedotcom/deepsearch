from typing import Any, TypedDict


class ProfessionalEmployment(TypedDict, total=False):
    company_id: str | None
    company_name: str | None
    company_url: str | None
    title: str | None
    function: str | None
    seniority: str | None
    location: str | None
    started_at: str | None
    ended_at: str | None
    current: bool | None


class ProfessionalPerson(TypedDict, total=False):
    provider: str
    provider_record_id: str
    source_urls: list[str]
    name: str | None
    first_name: str | None
    last_name: str | None
    headline: str | None
    summary: str | None
    location: str | None
    employments: list[ProfessionalEmployment]
    skills: list[str]
    data_as_of: str | None
    retention_expires_at: str | None
    permitted_uses: list[str]
    normalization: dict[str, Any]


class ProfessionalCompany(TypedDict, total=False):
    provider: str
    provider_record_id: str
    source_urls: list[str]
    name: str | None
    legal_name: str | None
    domains: list[str]
    description: str | None
    industries: list[str]
    locations: list[str]
    founded_year: int | None
    company_type: str | None
    employee_count: int | None
    employee_count_type: str | None
    ticker: str | None
    data_as_of: str | None
    retention_expires_at: str | None
    permitted_uses: list[str]


class ProfessionalPost(TypedDict, total=False):
    provider: str
    provider_record_id: str
    author_record_id: str | None
    source_urls: list[str]
    text: str | None
    published_at: str | None
    engagement: dict[str, int | None]
    data_as_of: str | None
    retention_expires_at: str | None
    permitted_uses: list[str]


class ProfessionalEngager(TypedDict, total=False):
    provider: str
    provider_record_id: str
    source_urls: list[str]
    engagement_type: str
    reaction_type: str | None
    comment_text: str | None
    name: str | None
    headline: str | None
    title: str | None
    company_name: str | None
    location: str | None
    source_post_url: str | None
    data_as_of: str | None
    retention_expires_at: str | None
    permitted_uses: list[str]


class BusinessEmailRecord(TypedDict, total=False):
    email: str
    status: str


class ProfessionalBusinessContact(TypedDict, total=False):
    provider: str
    provider_record_id: str
    source_urls: list[str]
    business_emails: list[BusinessEmailRecord]
    match_confidence: float | None
    data_as_of: str | None
    retention_expires_at: str | None
    permitted_uses: list[str]


class CompanyHeadcountPoint(TypedDict, total=False):
    period_start: str | None
    period_end: str | None
    value: int
    value_type: str
    provider_metric: str | None
    methodology: str | None
    data_as_of: str | None
    confidence: float | None


class CompanyHeadcountHistory(TypedDict, total=False):
    provider: str
    provider_record_id: str
    company_name: str | None
    source_urls: list[str]
    granularity: str
    points: list[CompanyHeadcountPoint]
    retention_expires_at: str | None
    permitted_uses: list[str]
