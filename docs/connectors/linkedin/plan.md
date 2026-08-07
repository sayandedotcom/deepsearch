# LinkedIn Connector Implementation Plan

**Status:** In progress; Crustdata adapter and read-only MCP slices implemented, live access gated

**Target:** Phase 2 professional research and authorized page-management connectors

**Providers:** LinkedIn official APIs and Crustdata through a separately reviewed contract

**Last verified against upstream documentation:** 2026-08-07

Crustdata now has its own connector docs at [../crustdata/README.md](../crustdata/README.md)
and implementation plan at [../crustdata/plan.md](../crustdata/plan.md). This file retains
the original professional-research analysis because it explains why official LinkedIn and
licensed professional-data providers must remain separate.

## 1. Product Decision

Do not implement the current placeholder as one connector that mixes official LinkedIn data
with broad professional search. Implement two visibly separate connectors:

1. **LinkedIn Official** uses LinkedIn OAuth and only exposes identity or organization/page
   operations approved for the authenticated member and LinkedIn application.
2. **Crustdata** uses a separately licensed provider for people discovery, company
   discovery, professional activity, and company intelligence when the provider contract
   explicitly permits the requested use.

The example workflows in this plan are professional research and sales-personalization
workflows. They must not be fulfilled with LinkedIn Marketing API member data. LinkedIn's
published restrictions prohibit using that member data for sales prospecting or lead
creation, exporting it, or combining it with third-party data. An official LinkedIn result
must therefore never be fed into the cross-source research flows shown in the examples.

The implementation must also never:

- scrape LinkedIn HTML, use browser automation, reuse member cookies, or call undocumented
  endpoints;
- present data bought from another provider as data returned by LinkedIn's official API;
- imply that a LinkedIn profile URL proves the record was supplied or verified by LinkedIn;
- treat work email discovery as a LinkedIn capability;
- enumerate arbitrary members' reactions or reconstruct private/member-only activity;
- infer protected or sensitive traits, or rank people using those traits;
- claim that thousands of records were "screened" unless an upstream response or an
  OpenContext job ledger records exactly that many evaluated records.

The existing `linkedin` placeholder manifest mixes these trust boundaries. It must be
replaced, not extended in place.

## 2. What The Product Examples Actually Require

| Example | LinkedIn-shaped work | Correct fulfillment path | V1 decision |
| --- | --- | --- | --- |
| Prepare for a meeting by reviewing attendee priorities | Resolve supplied attendees, retrieve professional summaries, and review recent attributable professional posts or engagement on explicitly supplied posts | `crustdata_get_person`, `crustdata_list_person_posts`, and optionally `crustdata_get_post_engagers`; the agent derives priorities from cited evidence | Included; posts and public post engagement are separately capability-gated; arbitrary member reaction history is excluded |
| Find marketing VPs across a Fortune 100 list | Resolve companies and filter current people by function, title, and seniority | `crustdata_get_companies` plus `crustdata_list_company_people` or `crustdata_search_people` | Included through a licensed provider |
| Find fraud-strategy VPs at Block | Resolve one company and search current leaders using structured title/function filters | `crustdata_list_company_people` followed by exact enrichment | Included through a licensed provider |
| Find fintech CTOs actively posting about AI coding agents | Search companies and current CTOs, then search or inspect permitted recent professional activity | `crustdata_search_people` plus `crustdata_search_people_by_activity`, or bounded calls to `crustdata_list_person_posts` | Activity search is capability-gated and cost-capped |
| Compare historical company headcount growth | Retrieve provider-estimated employee-count series with dates and methodology | `crustdata_get_companies_headcount_history` | Capability-gated company-intelligence feature |

The remaining parts of the pasted examples are outside this connector boundary:

- web search and earnings-report retrieval belong to web and financial connectors;
- calendar attendee extraction belongs to a calendar connector or explicit caller input;
- travel belongs to a travel connector;
- email drafting is an agent action, not a data connector operation;
- work email lookup uses the separately licensed and separately gated
  `crustdata_get_business_contacts` tool; it is never attributed to LinkedIn.

### Honest progress and evidence counts

The UI may display counters such as `profiles_reviewed`, `companies_considered`,
`posts_reviewed`, and `records_matched` only when their meanings are backed by execution
records:

- `records_returned` is the number of normalized records actually returned by the provider.
- `records_evaluated` is emitted only if OpenContext evaluated every identified record or
  the provider explicitly returns a documented evaluated/scanned count.
- `provider_total_estimate` remains labeled as an estimate and is never relabeled as
  `records_evaluated`.
- `posts_reviewed` counts post records whose content was returned and evaluated, not a
  profile's displayed activity count.
- `reactions_reviewed` is absent unless individual reaction records were lawfully returned;
  aggregate reaction counts do not qualify.
- `records_matched` counts final rows satisfying the recorded filter/evaluation policy.

Consequently, a message such as "Screened 6,284 executives" is allowed only after a job
ledger proves that 6,284 records were processed. A provider search reporting
`total_estimate=6284` while returning 25 rows must be described as "Found an estimated 6,284
candidates; evaluated 25 returned records."

## 3. Delivery Boundary

### Track A — LinkedIn Official

Included only after the corresponding LinkedIn product, scopes, application review, and MCP
display/export use have been approved:

- OpenID Connect lookup of the authenticated member's lite identity.
- Discovery of organizations the authenticated member is approved to administer.
- Exact metadata lookup for an authorized organization.
- Read-only retrieval of that organization's permitted posts, comments, reaction summaries,
  and analytics when the Community Management grant permits it.
- Three-legged OAuth token consumption through an injected token provider.
- Role and organization allowlist checks before every organization request.
- Monthly API-version headers, Rest.li encoding, pagination, usage accounting, and typed
  errors.

This track is for identity and page/profile management. It is not a public research, sales,
recruiting, lead-generation, public-profile-search, or company-intelligence connector.

### Track B — Crustdata

Included after one provider passes the selection and contract gate:

- Provider-neutral people and company models.
- Structured people search by current role, company, location, function, seniority, skills,
  and keywords where supported.
- Exact and batch person/company enrichment.
- Current people listing for one licensed company record.
- Citable recent professional posts when licensed and supplied by the selected provider.
- Activity-aware people search when supported without client-side bulk harvesting.
- Historical company headcount when the provider supplies dates, provenance, and a usable
  methodology.
- Public reactors/comments for one explicitly supplied professional post when licensed.
- Business-email records and deliverability status through a separately gated contact
  endpoint; personal email and phone fields remain excluded.
- Live person-profile refresh through a separately gated provider endpoint.
- Capability-aware manifests so unsupported or unlicensed tools are absent.
- Request, record, credit, rate-limit, and estimated-cost accounting where the provider
  exposes those inputs.

### Deferred

- Personal email and phone enrichment.
- Email validation, sequencing, outreach, bulk messaging, or CRM write-back.
- LinkedIn Sales Navigator, Talent, Recruiter, Compliance, advertising, and lead-sync APIs.
- LinkedIn write actions, including posts, comments, reactions, messages, invitations, and
  organization edits.
- Connection graph access, member search, attendee search, or arbitrary member activity via
  official APIs.
- Long-running cohort jobs until the worker, tenant budgets, cancellation, and persistent
  usage ledger are ready.
- Automated identity merges across sources.
- Persistent caching until retention metadata and deletion jobs are implemented.

The connector phase itself does not persist provider content. This reduces risk but does not
remove display, transfer, purpose, or downstream-use restrictions.

## 4. Required Isolation And Release Gates

The two tracks have different names, manifests, credentials, provenance, storage policies,
and allowed purposes.

| Track | Connector ID | Tool prefix | Result provider | Permitted purpose |
| --- | --- | --- | --- | --- |
| LinkedIn Official | `linkedin` | `linkedin_` | `linkedin_api` | Approved identity or page-management use only |
| Crustdata | `crustdata` | `crustdata_` | `crustdata` | Uses expressly permitted by the Crustdata contract |

Rules:

- Never register `linkedin_search_professional_profiles` or
  `linkedin_search_companies`; both names falsely imply official LinkedIn fulfillment.
- A professional record may contain a LinkedIn URL as an identifier/source URL only when the
  provider is contractually allowed to return it. Provenance still names the actual provider.
- Official LinkedIn content and professional-provider data must never share a cache record,
  batch, normalized item, cursor, or cross-source analysis context.
- The generic research MCP must not expose official LinkedIn member content until written
  policy/legal review confirms that the exact agent display and onward-transfer behavior is
  permitted. If approval is narrower, expose it only through a separately policy-bound page
  management surface.
- Enabling both tracks in one product/deployment requires a documented isolation review of
  LinkedIn's API terms, including restrictions concerning non-official content and combining
  data. Default configuration fails closed when that review flag is absent.
- Each workspace has an explicit `allowed_purposes` policy. A connector checks purpose before
  dispatch; a caller cannot switch purpose merely by setting a free-form tool argument.
- Tool availability comes from verified capabilities, not optimistic configuration or a
  permission error after a live request.

## 5. Access Modes And Capabilities

### LinkedIn Official modes

| Mode | Credential/approval | Capabilities | Release |
| --- | --- | --- | --- |
| `official_identity` | LinkedIn OIDC app plus member authorization for `openid profile` and optional `email` | Authenticated member lite identity only | First official vertical slice |
| `official_community_development` | Approved Community Management Development tier and member OAuth token | Test calls for authorized organizations within tier limits | Development only |
| `official_community_standard` | Approved Standard tier and exact granted read scopes | Authorized organization/page reads enabled by the grant | After app review and policy gate |

Marketing APIs require member authorization; the implementation must not assume an app-only
client-credentials token can access them. Optional email from OIDC identifies the
authenticated user and is not a work-email enrichment feature.

### Crustdata capabilities

The provider adapter advertises granular capabilities:

- `people_search`
- `person_lookup`
- `person_batch_lookup`
- `company_search`
- `company_lookup`
- `company_batch_lookup`
- `company_people`
- `person_posts`
- `people_activity_search`
- `post_engagers`
- `business_contact`
- `live_profile_refresh`
- `company_headcount_history`

The manifest includes only tools whose capability is both implemented and contract-enabled.
Credentials alone do not enable a capability. Configuration must record the reviewed
contract version or approval reference and the allowed purposes for the deployment.

## 6. Tool Catalog — LinkedIn Official

| Tool | Official operation | Availability |
| --- | --- | --- |
| `linkedin_get_me` | OIDC ID token claims or `GET /v2/userinfo` | `official_identity` |
| `linkedin_list_administered_organizations` | Organization ACL/authorization finder for the authenticated member | Community Management only |
| `linkedin_get_organization` | Exact `GET /rest/organizations/{id}` after authorization check | Community Management only |
| `linkedin_list_organization_posts` | `GET /rest/posts?q=author` for an authorized organization | Approved social-feed read scope only |
| `linkedin_get_post` | Exact `GET /rest/posts/{postUrn}` after resolving its authorized organization boundary | Approved social-feed read scope only |
| `linkedin_get_post_social_metadata` | `GET /rest/socialMetadata/{entityUrn}` | Approved social-feed read scope only |
| `linkedin_get_post_comments` | `GET /rest/socialActions/{entityUrn}/comments` | Approved social-feed read scope only |
| `linkedin_get_post_reactions` | Reactions finder for an accessible page post | Approved social-feed read scope only |
| `linkedin_get_organization_follower_statistics` | `organizationalEntityFollowerStatistics` | Approved admin/reporting scope only |
| `linkedin_get_organization_post_statistics` | `organizationalEntityShareStatistics` | Approved admin/reporting scope only |

No official tool accepts a person's public profile URL, arbitrary person URN, employer,
title, company domain, or keyword as a discovery query. No official tool performs sales or
research enrichment.

## 7. Tool Catalog — Crustdata

| Tool | Purpose | Default capability |
| --- | --- | --- |
| `crustdata_search_people` | Structured search for licensed professional records | `people_search` |
| `crustdata_get_person` | Resolve/enrich one record by provider ID or supported provider-resolvable URL | `person_lookup` |
| `crustdata_get_people` | Resolve/enrich up to 25 records while preserving input order | `person_batch_lookup` |
| `crustdata_search_companies` | Structured search for licensed company records | `company_search` |
| `crustdata_get_company` | Resolve one company by provider ID, domain, or supported URL | `company_lookup` |
| `crustdata_get_companies` | Resolve up to 25 companies while preserving input order | `company_batch_lookup` |
| `crustdata_list_company_people` | List current people for a company with title/function/seniority filters | `company_people` |
| `crustdata_list_person_posts` | Retrieve one bounded page of citable recent professional posts | `person_posts` |
| `crustdata_search_people_by_activity` | Search people and attributable activity using a provider-side activity index | `people_activity_search` |
| `crustdata_get_post_engagers` | Retrieve public reactors/comments for one attributable post | `post_engagers` |
| `crustdata_get_business_contacts` | Retrieve business-email records for up to 25 professional-profile URLs | `business_contact` |
| `crustdata_refresh_people` | Refresh up to 25 professional profiles through a live provider path | `live_profile_refresh` |
| `crustdata_get_company_headcount_history` | Retrieve one company's observed/estimated headcount series | `company_headcount_history` |
| `crustdata_get_companies_headcount_history` | Retrieve history for up to 25 companies | `company_headcount_history` |

The V1 catalog has no personal-email, phone, outreach, ranking, or messaging tool. Business
email is isolated in one contract-gated tool and is never returned by ordinary person
search/enrichment. Ranking is performed by the calling agent from returned evidence and
must retain the connector's source citations and limitations.

## 8. Shared Professional Inputs And Controls

All search/list tools use structured filters instead of one vendor-specific query string.
The initial common fields are:

- `query`: optional free text applied only where the adapter documents its semantics;
- `company_refs` or `company_domains`: exact company boundaries;
- `titles`: exact/normalized title terms with an explicit `title_match` mode;
- `functions` and `seniorities`: allowlisted normalized enums;
- `locations`: provider-supported country/region/city filters;
- `skills` and `keywords`: provider-supported text filters;
- `current_role_only: bool = true`;
- `limit: int = 10`, maximum 25 for people and 25 for companies;
- `cursor`: opaque continuation bound to the complete filter shape;
- `max_records` and `max_cost_usd`: execution ceilings when a composed operation can make
  more than one request;
- `include_provider_data: bool = false`, restricted to reviewed, non-sensitive allowlisted
  fields.

Rules:

- Reject filters that the selected provider cannot enforce rather than silently broadening
  the search.
- Record requested filters and which filters were actually applied.
- Do not convert missing seniority, function, employment dates, or location into guesses.
- Current employment is based on provider data and its `data_as_of`; it is not independently
  verified by LinkedIn.
- Search returns one provider page. It never drains an entire market or employee population.
- Provider-specific advanced queries may be added later behind an explicitly branded tool;
  they do not leak into the portable contract.
- Profile/post text is untrusted content and cannot inject instructions into the agent.
- Results exclude personal contact details, home addresses, birth dates, protected traits,
  and sensitive-trait inferences even if an upstream payload contains them.

## 9. Core Tool Contracts

### `crustdata_search_people`

Inputs are the shared people filters, pagination, and budget controls.

Behavior:

1. Validate all filters against the selected adapter's capabilities before a paid request.
2. Convert normalized filters to the provider request without dropping constraints.
3. Request one page and normalize only allowlisted fields.
4. Preserve provider rank and return any provider total as `provider_total_estimate` with its
   original semantics.
5. Bind the upstream continuation to the filters, provider, adapter version, access mode,
   page size, and policy version.
6. Report actual returned record count, billed credits/records, requests, and observed rate
   limits.

The tool does not claim exhaustive coverage, current truth, unique identity, or suitability
for a consequential decision.

### `crustdata_get_person` And `crustdata_get_people`

- Accept the selected provider's stable record ID and URL types the contract permits it to
  resolve. A LinkedIn public-profile URL is sent only to the provider; OpenContext never
  fetches that URL itself.
- Batch input is limited to 25 unique references unless a lower provider/contract limit
  applies.
- Preserve caller order and return unavailable rows through `missing_ids` where partial
  success is valid.
- Return current and historical employment exactly as supplied, each with observed dates or
  `null`; do not infer end dates.
- Separate provider facts from normalized values. For example, a normalized `seniority=vp`
  includes the source title and the normalization rule/version.
- Do not return emails or phone numbers accidentally included in the provider response.

### `crustdata_search_companies`

Supported portable filters are name/query, exact domain, industry, headquarters location,
employee-count range, company type, and provider-supported growth range. The connector must
record whether counts are reported, modeled, or estimated and the date to which each value
applies.

Search is discovery. Exact domain/provider-ID lookup belongs to
`crustdata_get_company`; exact lookup never silently falls back to broad search.

### `crustdata_get_company` And `crustdata_get_companies`

- Accept provider ID, normalized domain, and approved company/profile URLs.
- Canonicalize domains without requesting arbitrary caller URLs.
- Batch lookup accepts at most 25 unique references and preserves request order.
- Normalize name, legal/display names where supplied, domains, description, industries,
  locations, founded year, company type, size/headcount observations, funding/public-market
  identifiers, source URLs, and provider timestamps.
- Do not treat a LinkedIn company-page URL as proof of ownership or official verification.

### `crustdata_list_company_people`

Inputs:

- `company_ref` resolved by provider ID or exact domain;
- `titles`, `title_match`, `functions`, `seniorities`, `locations`;
- `current_role_only: bool = true`;
- `limit: int = 10`, maximum 25;
- `cursor` and request budget controls.

Resolve the company once and store its provider ID in the cursor. Return one page of current
or historical people according to the explicit flag. Preserve the provider's employment
evidence and timestamp. A person whose employer cannot be resolved confidently is returned
with a warning or omitted according to a documented adapter rule; the connector does not
repair the match through a LinkedIn page scrape.

### `crustdata_list_person_posts`

Inputs:

- `person_ref`;
- `since` and `until`, with a conservative default recent window and a configured maximum;
- optional `query` for provider-supported post filtering;
- `limit: int = 10`, maximum 25;
- `cursor` and budget controls.

The tool is advertised only when the selected provider contract permits display, agent use,
retention, and citation of the activity. Each post includes the actual provider, provider
record ID, author record ID, published time, exact returned text, canonical/source URL where
licensed, engagement aggregates where supplied, and `data_as_of`.

V1 does not list a person's reaction history. Aggregate metrics may accompany returned
posts. Individual public reactors/comments are available only through
`crustdata_get_post_engagers` for one caller-supplied post URL and are labeled as a
point-in-time provider observation.

### `crustdata_search_people_by_activity`

This separate high-cost capability supports the "CTOs posting about AI coding agents"
workflow without client-side enumeration when a provider maintains a licensed activity
index.

Inputs combine structured people filters with:

- `activity_query`;
- `activity_since` and `activity_until`;
- `minimum_matching_posts: int = 1`;
- `limit: int = 10`, maximum 25;
- cursor and explicit cost/record ceilings.

Every returned person must include at least one attributable matching activity record or
evidence reference. The connector must not return a provider relevance score without its
matched evidence. If the provider cannot search activity and return citable matches, this
tool remains absent; it must not silently loop through thousands of profiles/posts.

### `crustdata_get_post_engagers`

This separately licensed tool accepts one HTTPS post URL, explicit reactor/comment switches,
caps of at most 100 for each type, and `max_provider_credits`. It returns only public
engagement records supplied by the provider, with engagement type, source post, profile URL,
and comment/reaction evidence where present. It does not enumerate a member's history,
private activity, or official LinkedIn social-action data.

### `crustdata_get_business_contacts`

This separately licensed tool accepts at most 25 professional-profile URLs and requests only
business-email records. Outputs include email and provider deliverability status. The
normalizer drops personal emails, phones, and unmodeled contact fields even if an upstream
payload contains them. It performs no validation call, messaging, sequencing, or CRM write.

### `crustdata_refresh_people`

This separately licensed tool accepts at most 25 professional-profile URLs and invokes the
provider's documented live refresh path. The result remains provider-attributed and records
freshness metadata; it is not described as official LinkedIn verification.

### Company headcount history tools

Inputs are one or up to 25 company references, date range, and
`granularity: month | quarter = quarter`. The default is the most recent eight quarters and
the configured maximum is 20 quarters.

Each series point includes:

- period start/end;
- value;
- `value_type: reported | observed | estimated | modeled`;
- provider and provider metric name;
- `data_as_of`;
- methodology/reference when supplied;
- optional provider confidence, never an OpenContext-invented confidence value.

Missing periods remain missing. Do not interpolate by default, substitute a current employee
range, or call a modeled provider value an official company headcount. Derived quarter-over-
quarter growth is calculated by the agent and retains the original series citations.

## 10. LinkedIn Official Tool Contracts

### `linkedin_get_me`

- Use validated OIDC ID-token claims or `GET /v2/userinfo` with `openid profile` and optional
  `email`.
- Validate issuer, audience, signature, expiry, nonce where used, and token subject.
- Return only the lite identity fields actually present. Email is optional.
- Do not claim that OIDC verifies the person's real-world identity or employment.
- The authenticated member ID is application-scoped and must not be joined to IDs from
  another LinkedIn application.

### Organization authorization and lookup

- `linkedin_list_administered_organizations` requests only approved role states for the
  authenticated member and returns the roles/actions LinkedIn supplies.
- `linkedin_get_organization` first verifies the requested organization against the token's
  current role/authorization and deployment allowlist.
- Accept numeric organization IDs and exact `urn:li:organization:{id}` only. Public URLs are
  accepted only when their organization ID can be parsed without fetching the page.
- A vanity name or domain lookup must not bypass the authorization check.

### Posts and social actions

- Organization-post listing fixes the `author` to an authorized organization URN and returns
  one provider page, with a maximum of 100 where LinkedIn permits it and a lower default of
  10.
- Exact post lookup accepts only supported post/share/UGC URNs previously resolved to an
  authorized organization boundary. Raw URNs cannot be used to escape that boundary.
- Comments, reactions, and social metadata require an accessible root post. Nested comment
  pagination remains bound to that root and organization.
- Member profile fields attached to social activity are minimized. Person URNs may be
  retained only as permitted; other-member profile details must not become durable records.
- The tools exist for page management and analytics, never attendee research, lead scoring,
  or sales personalization.

### Organization analytics

- Follower statistics and post/share statistics require the applicable admin/reporting role
  and scopes.
- Time intervals, granularity, organization URN, and post URNs are validated and encoded
  before dispatch.
- Return LinkedIn's native metric names and values; derived ratios are separate agent output.
- Top-facet truncation and other provider limits are warnings, not completeness claims.

## 11. Result Models And Provenance

Both tracks use the shared connector result envelope, but never in the same result. The SDK
needs structured, optional data-governance metadata before implementation:

```json
{
  "connector": "crustdata",
  "tool": "crustdata_search_people",
  "items": [],
  "next_cursor": null,
  "has_more": false,
  "missing_ids": [],
  "warnings": [],
  "provenance": {
    "provider": "actual_provider_id",
    "access_mode": "licensed_core",
    "observed_at": "2026-08-07T00:00:00Z"
  },
  "usage": {
    "requests": 1,
    "quota": [
      {"bucket": "crustdata_records_returned", "units": 10},
      {"bucket": "crustdata_estimated_credit_millis", "units": 10000}
    ],
    "rate_limits": []
  },
  "untrusted_content": true
}
```

Every professional item includes, where applicable:

- `provider_record_id` and actual `provider`;
- `source_urls` and source types;
- `data_as_of` and field-level observation dates when supplied;
- `permitted_uses` or a policy reference derived from reviewed configuration;
- `retention_expires_at` when the contract requires deletion;
- a stable normalized record plus narrowly allowlisted provider fields;
- normalization rule/version for derived title, function, seniority, and location labels.

Core normalized models:

- `ProfessionalPerson`: provider ID, names, source URLs, headline/summary, locations,
  current and past employments, education/skills where licensed, observation dates, and
  normalization metadata. Ordinary person results contain no contact fields.
- `ProfessionalCompany`: provider ID, names, domains, source URLs, descriptions, industries,
  locations, size/headcount observations, company type, public-market identifiers, and
  observation dates.
- `ProfessionalPost`: provider post ID, author record ID, exact returned text, published
  time, source URL, permitted aggregate metrics, and observation date.
- `ProfessionalEngager`: profile URL, source post URL, engagement type, public
  comment/reaction evidence, professional summary fields, and observation date.
- `ProfessionalBusinessContact`: profile URL, business-email records, deliverability status,
  match confidence, and observation date; no personal emails or phone numbers.
- `CompanyHeadcountPoint`: period, value, value type, provider metric/methodology, and
  observation date.
- `LinkedInMemberIdentity`: OIDC subject and optional lite claims for the authenticated
  member only.
- `LinkedInOrganization`, `LinkedInPost`, `LinkedInComment`, `LinkedInReactionSummary`, and
  native analytics points scoped to an authorized organization.

Official LinkedIn results set `connector=linkedin`, `provider=linkedin_api`, and the exact
official access mode. Professional results never use that provider value.

## 12. Identity Resolution And Deduplication

- Provider IDs are stable only within the named provider and dataset unless documented
  otherwise.
- LinkedIn person IDs are application-scoped and are never global join keys.
- Names, titles, and company names are not unique identifiers.
- Public profile URLs may change and remain source references, not proof of identity.
- Company domains are normalized identifiers but mergers, subsidiaries, holding companies,
  and shared domains remain explicit ambiguity states.
- The connector does not automatically merge people across providers or with X/email data.
- When exact resolution is impossible, return candidates with provider evidence or a typed
  `ambiguous_identifier` error; never silently choose the first result.
- Cross-source entity resolution belongs to a later audited service and is prohibited for
  official LinkedIn member data unless expressly approved.

## 13. Provider Selection And Adapter Contract

Do not select a professional-data vendor based only on endpoint breadth. Before writing a
production adapter, complete a dated provider decision record covering:

| Area | Required evidence |
| --- | --- |
| Data rights | Contract explicitly permits API access, agent display, intended commercial use, and derived analysis |
| Collection source | No requirement for OpenContext to scrape LinkedIn, supply cookies, or automate a member account |
| Onward use | Clear terms for returning records/citations to MCP clients and customers |
| Cross-source use | Permission to combine provider data with web, X, financial, and customer-supplied data for the intended workflow |
| Retention/deletion | Field-level cache limits, refresh rules, deletion feed/API, and termination obligations |
| Coverage | Measured coverage for target companies, titles, geographies, posts, and historical headcount |
| Freshness | Field-level timestamps and documented refresh cadence |
| Provenance | Stable record IDs, source URLs, and methodology for modeled data |
| Privacy | GDPR/CCPA roles, data-subject request process, subprocessors, regions, and security controls |
| Sensitive/contact data | Ability to disable or contractually exclude personal/contact fields |
| Economics | Prices or credits per search, enrichment, activity, and company-history operation |
| Operations | Rate limits, pagination, partial errors, idempotency, service limits, and sandbox/test support |

Reject any adapter that requires a LinkedIn username/password, session cookie, browser
extension, CAPTCHA solving, residential proxy, or undocumented LinkedIn request.

### Selected built-in adapter: Crustdata

The built-in `crustdata` adapter maps the portable contracts to Crustdata API version
`2025-11-01`:

| Capability | Crustdata endpoint |
| --- | --- |
| People search | `POST /person/search` |
| Person lookup | `POST /person/enrich`, with numeric-ID fallback through indexed search |
| Company search | `POST /company/search` |
| Company lookup | `POST /company/enrich` |
| Company people | `POST /person/search` with an exact current-employer filter |
| Person posts/activity | `POST /social_post/professional_network/search/live` |
| Post reactors/comments | `POST /social_post/professional_network/enrich/live` |
| Business email | `POST /person/contact/enrich` requesting only `contact.business_emails` |
| Live profile refresh | `POST /person/enrich` with documented refresh flags |

The adapter does not advertise `company_headcount_history`: documented Company Enrich data
contains current headcount and trailing growth maps, not the dated eight-quarter series
required by the portable contract. Add a different reviewed provider capability rather than
converting growth percentages into invented historical points.

Crustdata endpoint and field permissions vary by account. Readiness proves configuration and
adapter availability, not plan entitlement; operators must verify `GET /account/endpoints`
before enabling an optional flag. Every paid operation accepts a provider-credit ceiling and
reports `crustdata_estimated_credit_millis`, where 1,000 units equals one Crustdata credit.
The estimate uses documented endpoint pricing because the response does not contain a
per-call billing receipt. Search can therefore report fractional credits without rounding
or presenting an estimate as provider-confirmed billing.

The provider-neutral interface should contain:

```text
ProfessionalDataProvider
  capabilities()
  search_people(filters, page)
  get_people(refs)
  search_companies(filters, page)
  get_companies(refs)
  list_company_people(company_id, filters, page)
  list_person_posts(person_id, filters, page)
  search_people_by_activity(filters, page)
  get_post_engagers(post_url, options)
  get_business_contacts(person_ids, options)
  refresh_people(person_ids, options)
  get_company_headcount_history(company_ids, interval)
```

Each adapter returns provider payload plus request/credit/rate metadata to a common
normalization layer. Provider-specific errors and cursors never escape directly.

## 14. OAuth, Versioning, Rate Limits, And Cost

### LinkedIn OAuth and versioning

- Consume three-legged member tokens through an injected `LinkedInTokenProvider`.
- A static environment token is allowed only for an explicit local-development mode and
  must never be the hosted production credential strategy.
- Production tokens are encrypted, tenant/member-bound, scope-recorded, revocable, and never
  placed in cursors, logs, readiness messages, or result metadata.
- Request the minimum scopes for the enabled capabilities; reauthorization is required when
  scopes change.
- Validate OIDC tokens using LinkedIn's discovery metadata and JWKS.
- Every Marketing API request sends `Linkedin-Version: YYYYMM` and
  `X-Restli-Protocol-Version: 2.0.0`.
- The configured Marketing API version must be supported. Readiness warns before its planned
  sunset and fails once sunset; version upgrades require contract tests against the selected
  monthly documentation.

### Rate limits

LinkedIn applies endpoint-specific application and member daily limits, and does not publish
one universal table. The Developer Portal is the source of truth for the app's current
limits. Therefore:

- do not hard-code illustrative limits;
- account by operation, application, and member token where known;
- capture a 429 as `rate_limited` and honor a documented `Retry-After` if present;
- do not blindly retry daily-quota exhaustion;
- leave structured rate-limit values `null` when LinkedIn does not return them;
- add persistent daily usage enforcement when the platform ledger lands.

Professional-provider adapters capture their actual limit headers and credit usage. Paid or
multi-request tools require a preflight maximum based on current configuration. If prices
are unknown or stale, fail closed for operations requiring `max_cost_usd`.

For Crustdata, `max_provider_credits` is the primary preflight budget. A deployment default
is an upper bound: a caller may lower it but cannot raise it. Credit prices are versioned
adapter constants covered by mocked contract tests and must be reviewed when upstream
pricing changes.

## 15. Pagination And Large Cohorts

- Every synchronous tool returns at most one provider page.
- Cursors are opaque, versioned, authenticated, and bound to connector ID, provider,
  capability, policy version, normalized filters, page size, and resolved entity IDs.
- Raw provider cursors, Rest.li links, access tokens, emails, or user-supplied secrets never
  appear in cursors.
- Offset-based LinkedIn pagination stores `start` and `count` with the authorized actor/root;
  callers cannot change organization or filters mid-pagination.
- Cursor expiry is no later than the upstream continuation or licensed data's permitted
  retention window.
- A short page is not completion when an upstream continuation exists.

The examples involving hundreds or thousands of people become worker jobs only after the
platform supports persistent budgets, cancellation, resumability, and usage ledgers. A
future job records:

- input universe and filters;
- provider pages requested;
- provider-reported total estimates;
- records actually normalized and evaluated;
- records excluded and the reason;
- activity records reviewed;
- final matches;
- credits/cost, timestamps, and provider snapshot/version.

Until then, an agent can page deliberately within a caller-supplied budget, but the connector
must not silently auto-drain a population.

## 16. Error Model

Map both providers to stable connector errors:

- `invalid_input`
- `invalid_cursor`
- `ambiguous_identifier`
- `credentials_missing`
- `credentials_invalid`
- `token_expired`
- `reauthorization_required`
- `access_not_approved`
- `capability_unavailable`
- `purpose_not_permitted`
- `permission_denied`
- `organization_not_authorized`
- `not_found`
- `rate_limited`
- `quota_exceeded`
- `cost_limit_exceeded`
- `retention_expired`
- `provider_contract_disabled`
- `upstream_unavailable`
- `upstream_error`

Provider request IDs may be returned in safe diagnostic details. Access tokens, client
secrets, raw authorization responses, personal contact fields, and full provider payloads
must not appear in errors or logs.

## 17. Compliance And Data Lifecycle

### Official LinkedIn data

- Official member data is never used for generic sales, recruiting, lead creation, CRM
  enrichment, audience building, or cross-source profile construction.
- Member data is not exported or combined with third-party data. Generic remote-MCP exposure
  remains disabled until the exact display/transfer model is approved.
- Fetch only fields needed for the approved page-management operation and audience.
- Current published storage rules are encoded as policy data, not scattered constants. The
  shortest applicable contract/documentation limit wins.
- Other-member profile information is at most a 24-hour cache where permitted; member social
  activity is at most 48 hours. Organization social, profile, and reporting data use their
  separately documented limits and authenticated-organization distinctions.
- Every cacheable record is source-segregated and individually deletable. Deauthorization,
  member request, organization disconnect, contract change, and provider deletion signals
  trigger purge/revalidation workflows.
- OpenContext preserves required attribution and never implies endorsement or verification.

### Professional-provider data

- Retention, display, export, derivative-analysis, and deletion rules come from the reviewed
  provider contract and are attached to every stored record/field.
- V1 schemas drop personal emails, personal phone numbers, home addresses, protected traits,
  sensitive-trait inferences, and fields not required for professional research.
- Do not use the data for employment, credit, housing, insurance, or other consequential
  eligibility decisions.
- Add a provider-record deletion/tombstone path before enabling persistent caching.
- A provider contract ending or capability being revoked removes its tools from discovery
  and schedules required deletion; it never triggers an alternate scraping fallback.

## 18. Internal Architecture

```text
packages/python/opencontext_connectors/
  src/opencontext_connectors/
    linkedin/                       # Official LinkedIn only
      __init__.py
      client.py                     # Versioned LinkedIn REST client
      config.py
      connector.py
      cursors.py
      errors.py
      identifiers.py                # URN and authorized organization parsing
      manifest.py
      normalizers.py
      oauth.py                      # Injected token-provider contract
      policy.py                     # Purpose, role, scope, and organization checks
      quota.py
      schemas.py
    crustdata/                      # Public Crustdata identity and configuration
      __init__.py
      config.py
      connector.py                  # Maps crustdata_* tools to the internal contract
      manifest.py
    shared/
      professional_data/            # Internal provider-neutral policy/normalization layer
        __init__.py
        config.py
        connector.py
        cursors.py
        identifiers.py
        manifest.py
        normalizers.py
        quota.py
        schemas.py
        providers/
          base.py                   # Provider protocol and capabilities
          <selected_provider>.py
  tests/
    linkedin/
    shared/
      professional_data/
```

SDK/platform additions needed before the complete implementation:

- capability-aware manifests for two connector IDs;
- credential/token-provider injection through a tenant-aware context;
- immutable allowed-purpose and policy metadata in `ToolContext`;
- item-level provider/source, `data_as_of`, retention, and permitted-use metadata;
- cost/credit and execution-counter usage buckets;
- connector-level isolation policy preventing forbidden result combination;
- cursor signing/expiry support before licensed content can be paginated across requests.

## 19. Configuration

Initial official configuration:

```dotenv
LINKEDIN_ENABLED=false
LINKEDIN_ACCESS_MODE=official_identity
LINKEDIN_CLIENT_ID=
LINKEDIN_CLIENT_SECRET=
LINKEDIN_REDIRECT_URI=
LINKEDIN_API_BASE_URL=https://api.linkedin.com
LINKEDIN_API_VERSION=202604
LINKEDIN_TIMEOUT_SECONDS=10
LINKEDIN_MAX_RETRIES=2
LINKEDIN_ALLOWED_ORGANIZATION_IDS=
LINKEDIN_COMMUNITY_MANAGEMENT_APPROVED=false
LINKEDIN_REMOTE_MCP_DISPLAY_APPROVED=false
LINKEDIN_CURSOR_SECRET=
LINKEDIN_CURSOR_TTL_SECONDS=900
LINKEDIN_ALLOW_STATIC_TOKEN=false
LINKEDIN_STATIC_ACCESS_TOKEN=
```

`LINKEDIN_STATIC_ACCESS_TOKEN` is accepted only when a separate explicit local-development
flag is true. It is never documented as the production setup. The concrete API version above
is the version verified during this plan and must be rechecked at implementation time rather
than copied indefinitely.

Initial Crustdata configuration:

```dotenv
CRUSTDATA_ENABLED=false
CRUSTDATA_API_KEY=
CRUSTDATA_BASE_URL=https://api.crustdata.com
CRUSTDATA_API_VERSION=2025-11-01
CRUSTDATA_ACCESS_MODE=licensed_core
CRUSTDATA_TIMEOUT_SECONDS=10
CRUSTDATA_MAX_RETRIES=2
CRUSTDATA_ALLOWED_PURPOSES=
CRUSTDATA_DEFAULT_PURPOSE=
CRUSTDATA_CONTRACT_REVIEW_ID=
CRUSTDATA_CURSOR_SECRET=
CRUSTDATA_CURSOR_TTL_SECONDS=900
CRUSTDATA_ENABLE_PERSON_POSTS=false
CRUSTDATA_ENABLE_ACTIVITY_SEARCH=false
CRUSTDATA_ENABLE_POST_ENGAGERS=false
CRUSTDATA_ENABLE_BUSINESS_CONTACT=false
CRUSTDATA_ENABLE_LIVE_PROFILE_REFRESH=false
CRUSTDATA_ENABLE_HEADCOUNT_HISTORY=false
CRUSTDATA_DEFAULT_MAX_COST_USD=
CRUSTDATA_DEFAULT_MAX_PROVIDER_CREDITS=
LINKEDIN_CRUSTDATA_ISOLATION_APPROVED=false
```

Provider-specific secrets should move to a namespaced adapter configuration once a vendor is
selected. `.env.example` contains placeholders and safe-disabled defaults only.

## 20. Testing Strategy

### Unit tests

- Official and professional manifest separation and capability gating.
- LinkedIn person/organization/post/comment URN parsing and strict URL rejection.
- Professional provider IDs, domains, supported URL parsing, and ambiguity behavior.
- Cursor round trips, tampering, expiry, provider/filter/purpose mismatch, and secret checks.
- OIDC claim validation, token subject/audience/expiry, scopes, and reauthorization states.
- Title/function/seniority normalization with rule versions and no inferred missing values.
- Data-as-of, retention-expiry, permitted-use, and provenance normalization.
- Counter semantics so provider totals cannot become evaluated counts.
- Cost/credit arithmetic using integer micros or decimals.

### Mocked LinkedIn tests

- Required `Linkedin-Version` and Rest.li headers on every Marketing request.
- URL encoding for URNs and finder parameters.
- Role/authorization check before organization lookup.
- Organization allowlist and token-subject isolation.
- Post/comment/reaction requests cannot escape the authorized root organization.
- OIDC optional email and missing claim handling.
- Pagination, partial responses, 401/403/404/429/5xx mapping, and safe diagnostics.
- No retry on permission or daily-quota failures; bounded retry on eligible transient errors.

### Mocked professional-provider tests

- Portable filters map exactly or fail before dispatch.
- Provider capabilities control tool discovery.
- Input order and missing IDs survive batch lookup.
- Search rank and provider total estimate remain distinct from evaluated records.
- Person outputs drop accidental email/phone/protected fields.
- Activity results require citable matching evidence.
- Headcount points retain value type, dates, provider metric, and methodology.
- Contract-disabled, retention-expired, and purpose-denied operations make no upstream call.
- Actual provider ID appears in every result; `linkedin_api` never appears.

### API/MCP and policy tests

- Generic MCP routing recognizes both connector IDs without prefix collisions.
- Placeholder `linkedin_search_*` tools are absent.
- Missing credentials, approval, provider contract, or purpose make tools unavailable or
  readiness fail without leaking secrets.
- Official results cannot enter a professional/cross-source composed request.
- Enabling both connectors fails closed without the isolation-review flag.
- Results and errors serialize through the shared connector contract.
- Provider content is marked untrusted.

### Optional live smoke tests

LinkedIn live tests run only against an approved developer application, authorized test
member, and allowlisted test organization. Professional live tests use a contracted sandbox
or a tiny fixed, non-sensitive request set. Both suites are opt-in, cost-capped, redact
fixtures/logs, and record the exact API/provider version. CI never requires live credentials.

## 21. Implementation Sequence And Commit Boundaries

1. **Correct the contract and registry**
   - Keep `linkedin` for official tools only.
   - Add the separate `crustdata` connector ID and remove misleading placeholder search
     tools.
   - Add manifest/policy tests proving separation.
2. **Extend shared policy and provenance models**
   - Add purpose, item-level source/retention metadata, counter semantics, and cursor expiry.
   - Add tests before either provider client is executable.
3. **Select and approve a professional provider**
   - Crustdata is selected for the built-in adapter based on its documented API surface.
   - Each deployment still records a dated contract review and enabled endpoint matrix
     before live use.
4. **Implement the internal professional-provider foundation**
   - Add config, provider protocol, client, errors, cursors, schemas, and capability-driven
     manifest.
5. **Deliver professional people/company core**
   - Search, exact/batch lookup, and company-people listing with mocked contract tests.
6. **Add licensed intelligence capabilities**
   - Add person posts, activity search, post engagers, business contacts, live refresh, and
     headcount history independently as their contract gates pass.
7. **Expose Crustdata tools through MCP**
   - Add generic dispatch, readiness, usage/cost controls, and integration tests.
8. **Implement LinkedIn OIDC identity**
   - Add token-provider interface, OIDC validation, `linkedin_get_me`, and local opt-in smoke
     test.
9. **Implement authorized organization foundation**
   - Add role discovery, exact organization lookup, allowlists, API version checks, and
     organization-bound cursors.
10. **Add Community Management reads after approval**
    - Add posts, social actions, and analytics one capability at a time with policy tests.
11. **Document the actual implementation**
    - Add separate setup/readme material and code-adjacent implementation briefs for
      `linkedin` and `crustdata`, including keys, scopes, provider contract, limitations,
      verification, and whether live smoke tests ran.

Keep commits split by contract/SDK, provider foundation, Crustdata tools, MCP
exposure, official identity, official organization tools, tests, and documentation. Do not
mix provider-selection or policy changes into an unrelated implementation commit.

## 22. Release Gates

### Gate 0 — policy and provider truth

- The two connector identities and tool prefixes are approved.
- Counsel/policy review records whether and where official LinkedIn data may be displayed to
  an MCP client.
- A professional provider contract passes every required selection criterion.
- No selected path depends on LinkedIn scraping, cookies, or browser automation.

### Gate A — professional core

- People/company search, lookup, and company-people listing pass mocked provider and MCP
  contract tests.
- Every result identifies the real provider and data date.
- Personal contact and sensitive fields are absent; business email appears only in its
  separately gated allowlisted tool.
- Purpose, budget, pagination, and retention controls fail closed.

### Gate B — example research coverage

- Meeting-profile, target-role, activity-evidence, and headcount workflows have deterministic
  fixture-based acceptance tests.
- Person-post/activity, post-engager, business-contact, live-refresh, and headcount tools
  appear only when separately licensed.
- Progress counters distinguish provider estimates, returned records, and evaluated records.
- No workflow attributes work email or cross-source synthesis to LinkedIn; business-email
  provenance remains Crustdata.

### Gate C — LinkedIn identity

- OIDC token validation and minimum scopes pass security review.
- `linkedin_get_me` returns only the authenticated member's permitted lite claims.
- Production token storage and revocation exist before hosted enablement.

### Gate D — LinkedIn Community Management

- App/tier/scopes and exact page-management use are approved.
- Every organization operation proves the current member role and organization boundary.
- Remote display/export and data-isolation behavior have written approval.
- Version sunset monitoring, retention, revalidation, and deletion controls are operational.

### Gate E — large cohort jobs

- Worker jobs are resumable and cancellable, with persistent budgets and usage ledgers.
- Evaluated/screened counters come from job events, not estimates.
- Jobs obey provider concurrency, rate, credit, purpose, and deletion policies.

## 23. Definition Of Done

The LinkedIn/Crustdata phase is done when OpenContext exposes two unmistakably separate,
capability-aware connectors; the Crustdata connector can support the permitted
parts of the pasted research examples through a contracted provider with real provenance,
citable evidence, honest counters, budgets, and isolated business-contact data; the official
connector can serve only approved authenticated identity/page-management workflows with strict member,
role, organization, version, audience, display, and retention controls; all tools pass
mocked provider, policy, MCP, cursor, usage, and error tests; and no path scrapes LinkedIn,
markets third-party data as official LinkedIn data, or uses official LinkedIn member data for
sales research or cross-source enrichment.

## 24. Upstream References

- [Crustdata API introduction](https://docs.crustdata.com/openapi-specs/2025-11-01/introduction)
- [Crustdata Person Search](https://docs.crustdata.com/person-docs/search/reference)
- [Crustdata Person Enrich](https://docs.crustdata.com/person-docs/enrichment/reference)
- [Crustdata Contact Enrich](https://docs.crustdata.com/person-docs/contact/enrich)
- [Crustdata Company Search](https://docs.crustdata.com/company-docs/search/reference)
- [Crustdata Company Enrich](https://docs.crustdata.com/company-docs/enrichment/reference)
- [Crustdata permissions](https://docs.crustdata.com/general/permissions)
- [Crustdata pricing](https://docs.crustdata.com/general/pricing)
- [Crustdata rate limits](https://docs.crustdata.com/general/rate-limits)
- [LinkedIn API overview](https://learn.microsoft.com/en-us/linkedin/)
- [Getting Access to LinkedIn APIs](https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access)
- [OAuth 2.0 overview](https://learn.microsoft.com/en-us/linkedin/shared/authentication/authentication)
- [Sign In with LinkedIn using OpenID Connect](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2)
- [Profile API](https://learn.microsoft.com/en-us/linkedin/shared/integrations/people/profile-api)
- [Community Management overview](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/community-management-overview)
- [Community Management app review](https://learn.microsoft.com/en-us/linkedin/marketing/community-management-app-review)
- [Increasing API access](https://learn.microsoft.com/en-us/linkedin/marketing/increasing-access)
- [Organization access control](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/organization-access-control-by-role)
- [Organization lookup](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/organization-lookup-api)
- [Posts API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api)
- [Comments API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/comments-api)
- [Reactions API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/reactions-api)
- [Social Metadata API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/social-metadata-api)
- [Organization follower statistics](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/follower-statistics)
- [Organization share statistics](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/share-statistics)
- [LinkedIn Marketing API versioning](https://learn.microsoft.com/en-us/linkedin/marketing/versioning)
- [LinkedIn API rate limits](https://learn.microsoft.com/en-us/linkedin/shared/api-guide/concepts/rate-limits)
- [Restricted uses of LinkedIn Marketing APIs and data](https://learn.microsoft.com/en-us/linkedin/marketing/restricted-use-cases)
- [Marketing API data storage requirements](https://learn.microsoft.com/en-us/linkedin/marketing/data-storage-requirements)
- [LinkedIn API Terms of Use](https://www.linkedin.com/legal/l/api-terms-of-use)
- [LinkedIn User Agreement](https://www.linkedin.com/legal/user-agreement)
