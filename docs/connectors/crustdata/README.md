# Crustdata Connector

**Decision:** Separate public `crustdata` connector backed by an internal provider-neutral layer

**Provider ID and provenance:** `crustdata`

**API version:** `2025-11-01`

**Documentation verified:** 2026-08-07

## Why This Provider

Click exposes Crustdata as a provider for people and company research, and its connected MCP
uses a distinct `crustdata_*` namespace. LinkedIn may also appear as a separate UI/source
entry. Those identities must not be collapsed. Crustdata's documented API surface directly
covers the required people/company search, professional posts, public post
reactors/comments, business-email enrichment, and live profile refresh workflows.

OpenContext therefore exposes connector ID `crustdata`; every result says
`provider=crustdata`, and LinkedIn URLs are retained only as source identifiers. The
separate `linkedin` connector remains reserved for official LinkedIn OAuth/API operations.

The official LinkedIn connector docs live in [../linkedin/README.md](../linkedin/README.md).

This is a technical adapter decision, not blanket legal approval. Each deployment still
requires a dated contract review ID and purpose allowlist covering its intended use,
retention, agent display, cross-source processing, and privacy obligations.

## Endpoint Mapping

| OpenContext operation | Crustdata endpoint | Default state |
| --- | --- | --- |
| People search | `POST /person/search` | Core |
| Person lookup | `POST /person/enrich` or indexed numeric-ID search | Core |
| Company search | `POST /company/search` | Core |
| Company lookup | `POST /company/enrich` | Core |
| Company people | `POST /person/search` with exact employer filters | Core |
| Person posts | `POST /social_post/professional_network/search/live` | Disabled |
| Activity search | `POST /social_post/professional_network/search/live` | Disabled |
| Post reactors/comments | `POST /social_post/professional_network/enrich/live` | Disabled |
| Business email | `POST /person/contact/enrich` | Disabled |
| Live profile refresh | `POST /person/enrich` with refresh flags | Disabled |

Crustdata Company Enrich supplies current headcount and trailing growth maps. It does not
document the dated monthly/quarterly series required by
`crustdata_get_companies_headcount_history`, so the Crustdata capability set excludes
that tool.

## Required Configuration

```dotenv
CRUSTDATA_ENABLED=true
CRUSTDATA_API_KEY=<server-side-api-key>
CRUSTDATA_BASE_URL=https://api.crustdata.com
CRUSTDATA_API_VERSION=2025-11-01
CRUSTDATA_ACCESS_MODE=licensed_core
CRUSTDATA_CONTRACT_REVIEW_ID=<dated-review-id>
CRUSTDATA_ALLOWED_PURPOSES=sales_research
CRUSTDATA_DEFAULT_PURPOSE=sales_research
CRUSTDATA_CURSOR_SECRET=<at-least-32-random-characters>
CRUSTDATA_DEFAULT_MAX_PROVIDER_CREDITS=<maximum-credits-per-call>
```

Optional capabilities must be enabled separately:

```dotenv
CRUSTDATA_ENABLE_PERSON_POSTS=false
CRUSTDATA_ENABLE_ACTIVITY_SEARCH=false
CRUSTDATA_ENABLE_POST_ENGAGERS=false
CRUSTDATA_ENABLE_BUSINESS_CONTACT=false
CRUSTDATA_ENABLE_LIVE_PROFILE_REFRESH=false
```

If official LinkedIn tools are enabled in the same deployment, also require the documented
isolation review:

```dotenv
LINKEDIN_CRUSTDATA_ISOLATION_APPROVED=true
```

## Provider Account Checklist

Before enabling the connector, call Crustdata's free `GET /account/endpoints` endpoint or
inspect its dashboard and verify:

- each required path is enabled for the API key;
- the response fields used by the relevant normalizer are enabled;
- the active rate limit is acceptable;
- the account has enough credits and an operator-side spending limit;
- live Social Post and Contact Enrich access are included when their flags are enabled.

Application readiness verifies local configuration, adapter installation, and credential
presence. It does not make a paid probe or claim plan entitlement.

## Credit And Data Controls

- Every paid request has a preflight `max_provider_credits` upper bound.
- `CRUSTDATA_DEFAULT_MAX_PROVIDER_CREDITS` is a deployment ceiling. A caller may
  lower it but cannot raise it.
- `max_cost_usd` is rejected for Crustdata because this adapter has no reviewed
  credit-to-USD conversion; use `max_provider_credits`.
- Usage is reported as `crustdata_estimated_credit_millis`; 1,000 units equals one
  documented provider credit. It is labeled estimated because API responses do not include
  a per-request billing receipt.
- Search pagination uses signed OpenContext cursors; raw provider cursors do not leave the
  connector.
- Ordinary person tools discard all email/phone fields.
- The business-contact tool requests only `contact.business_emails` and returns only email,
  provider deliverability status, and match confidence.
- Post-engager retrieval is limited to one explicit HTTPS post URL and at most 100 reactors
  and 100 comments per call.
- No provider call uses LinkedIn credentials, cookies, browser automation, or HTML scraping.

## Verification Status

Mocked tests cover request bodies, version/auth headers, core normalization, public post
engagers, business-contact allowlisting, fractional credit accounting, rate-limit headers,
402/429 mapping, preflight budget rejection, capability-filtered MCP discovery, and
readiness. No live smoke test has been run because no reviewed Crustdata API key was
provided.

See [plan.md](plan.md) for the connector-specific implementation plan and future
documentation rules.

## References

- [UseClick connector catalog](https://www.useclick.ai/connectors)
- [Crustdata API introduction](https://docs.crustdata.com/openapi-specs/2025-11-01/introduction)
- [Person Search](https://docs.crustdata.com/person-docs/search/reference)
- [Person Enrich](https://docs.crustdata.com/person-docs/enrichment/reference)
- [Contact Enrich](https://docs.crustdata.com/person-docs/contact/enrich)
- [Company Search](https://docs.crustdata.com/company-docs/search/reference)
- [Company Enrich](https://docs.crustdata.com/company-docs/enrichment/reference)
- [Permissions](https://docs.crustdata.com/general/permissions)
- [Pricing](https://docs.crustdata.com/general/pricing)
- [Rate limits](https://docs.crustdata.com/general/rate-limits)
