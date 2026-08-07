# Shared Professional Data Layer

This package is internal infrastructure, not a connector exposed by the registry or MCP.
Public connectors such as `crustdata` adapt their tools and configuration to this shared
contract.

## Implemented

- A provider-neutral `ProfessionalDataProvider` interface with granular capabilities and a
  stable `ProviderResponse` carrying pagination, partial results, usage, rate limits, and
  provider totals.
- Safe-disabled configuration requiring the real provider ID, reviewed contract reference,
  allowed purpose, and cursor secret.
- Capability-aware tools for people/company search and lookup, company people, person posts,
  activity search, post engagers, business contacts, live profile refresh, and company
  headcount history where the installed provider supports it.
- A built-in Crustdata adapter using the versioned Person, Company, Contact, and Social Post
  APIs. Runtime provider creation and MCP readiness no longer require an injected test
  factory when the public Crustdata connector is configured.
- Purpose checks against immutable `ToolContext`/deployment policy before provider dispatch.
- Signed, expiring cursors bound to provider, filters, purpose, and contract-policy version.
- Stable person, company, post, engager, business-contact, and headcount normalization with
  actual provider attribution, observation/retention metadata, and permitted-use metadata.
- Allowlist normalizers that drop personal emails, phones, protected traits, and other
  unmodeled fields. The separately gated contact tool requests and returns only business
  email records and deliverability status.
- Crustdata preflight provider-credit ceilings and integer
  `crustdata_estimated_credit_millis` accounting, including fractional search credits
  without losing precision or implying the provider returned a billing receipt.
- Crustdata rejects `max_cost_usd` instead of inventing a credit-to-currency conversion.
- Crustdata rate-limit observation, bounded retry/backoff, typed 402/403/429/5xx errors, and
  API-key/version headers.
- Honest execution counters separating returned/evaluated records from a provider's total
  estimate.
- MCP registry/routing/readiness integration and mocked provider contract tests.

## Required Key And Contract Additions

Before live use, obtain a Crustdata API key and complete the provider contract review.
Configure the public `crustdata` connector rather than this internal package:

- `CRUSTDATA_ENABLED=true`;
- `CRUSTDATA_API_KEY`;
- `CRUSTDATA_BASE_URL=https://api.crustdata.com`;
- `CRUSTDATA_API_VERSION=2025-11-01`;
- `CRUSTDATA_CONTRACT_REVIEW_ID`;
- reviewed allowed/default purposes;
- a 32-character-or-longer cursor secret;
- only the optional capability flags the contract explicitly permits.

Crustdata endpoint permissions are plan-specific. Verify `/account/endpoints` permits every
enabled path. Person/company search and enrichment are separate entitlements from live
Social Post, contact enrichment, and live profile refresh. Keep these flags false unless the
key and reviewed contract cover the corresponding endpoint:

- `CRUSTDATA_ENABLE_PERSON_POSTS`;
- `CRUSTDATA_ENABLE_ACTIVITY_SEARCH`;
- `CRUSTDATA_ENABLE_POST_ENGAGERS`;
- `CRUSTDATA_ENABLE_BUSINESS_CONTACT`;
- `CRUSTDATA_ENABLE_LIVE_PROFILE_REFRESH`.

Set `CRUSTDATA_DEFAULT_MAX_PROVIDER_CREDITS` to a deployment-wide maximum request
budget. Callers can lower it with `max_provider_credits`; they cannot raise the deployment
default through a tool argument.

The vendor review must cover agent/MCP display, commercial purpose, cross-source analysis,
source rights, retention/deletion, privacy requests, pricing, and activity/headcount
methodology. A vendor requiring LinkedIn credentials, cookies, browser automation, CAPTCHA
solving, or scraping is not eligible.

## Provider-Specific Limits

- Crustdata does not advertise the generic `company_headcount_history` capability because
  its documented company enrichment supplies current headcount and trailing growth metrics,
  not the dated eight-quarter series required by that contract.
- Crustdata exact person lookup and live refresh require professional-profile URLs, except
  numeric Crustdata IDs can be resolved through indexed search.
- Social Post endpoints are live, plan-gated operations and may take substantially longer
  than indexed search.
- Post engagers are point-in-time public reactors/comments. They are not described as an
  official LinkedIn API result or as a person's complete reaction history.

## Not Yet Implemented

- Personal email or phone enrichment, email sending/validation, outreach, or CRM writes.
- Persistent deletion feeds/cache jobs and large resumable cohort jobs.
- Cross-provider automatic identity merging.
- A Fiber AI provider adapter.

## Verification

Mocked tests cover Crustdata request mapping, provider responses, fractional credit usage,
rate-limit headers, preflight budget denial, capability gating, source attribution,
business-contact allowlisting, people search, batches/partial results, activity evidence,
headcount value types, purpose denial, signed cursor tampering, provider mismatch, and MCP
discovery/readiness. No live smoke test has been run because no reviewed Crustdata key was
provided.
