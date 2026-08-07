# LinkedIn Connector

OpenContext exposes `linkedin` as the official LinkedIn connector. It is separate from
the licensed [Crustdata connector](../crustdata/README.md), even when Crustdata records
contain LinkedIn profile URLs as source identifiers.

The LinkedIn connector does not scrape LinkedIn pages, use member cookies, perform browser
automation, or present third-party professional data as official LinkedIn API data.

## Current Implementation

LinkedIn Official currently implements:

- `linkedin_get_me`;
- `linkedin_list_administered_organizations`;
- `linkedin_get_organization`.

The organization tools require approved Community Management access, a deployment
organization allowlist, a current approved role returned by LinkedIn, and a signed
pagination secret.

Professional people/company search, professional activity, business email lookup, and
company intelligence belong to the separate [Crustdata connector](../crustdata/README.md).

## Setup

Official tools are disabled by default. The initial local-development setup consumes a
short-lived member token explicitly supplied by the operator:

```dotenv
LINKEDIN_ENABLED=true
LINKEDIN_ACCESS_MODE=official_identity
LINKEDIN_API_BASE_URL=https://api.linkedin.com
LINKEDIN_API_VERSION=202604
LINKEDIN_REMOTE_MCP_DISPLAY_APPROVED=true
LINKEDIN_ALLOW_STATIC_TOKEN=true
LINKEDIN_STATIC_ACCESS_TOKEN=<short-lived-development-token>
```

Static tokens are for local development only. Hosted production must inject encrypted,
tenant/member-bound OAuth tokens through `LinkedInTokenProvider` and implement revocation
and reauthorization.

Community Management additionally requires:

```dotenv
LINKEDIN_ACCESS_MODE=official_community_development
LINKEDIN_COMMUNITY_MANAGEMENT_APPROVED=true
LINKEDIN_ALLOWED_ORGANIZATION_IDS=123456
LINKEDIN_CURSOR_SECRET=<at-least-32-random-characters>
```

Use `official_community_standard` only after LinkedIn grants that tier and the exact read
scopes. The connector does not infer approval from a successful token or request.

If official LinkedIn and Crustdata are enabled in the same deployment,
`LINKEDIN_CRUSTDATA_ISOLATION_APPROVED=true` is required. This flag records a completed
review; it is not a substitute for one.

## Runtime Guarantees

- Official LinkedIn and Crustdata tool prefixes and provenance remain distinct.
- Official LinkedIn tools only expose identity and approved organization data.
- Cursors are HMAC-signed, expire, and bind filters, access mode, and policy version.
- Organization reads enforce both LinkedIn role data and deployment allowlists.
- Official LinkedIn data is not used for sales prospecting, lead generation, email
  discovery, or cross-source enrichment workflows.

See [plan.md](plan.md) for the full compliance, tool, testing, and release plan.
