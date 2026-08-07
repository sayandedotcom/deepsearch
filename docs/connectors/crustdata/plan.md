# Crustdata Connector Implementation Plan

**Status:** In progress; adapter and read-only MCP slices implemented, live access gated

**Target:** Licensed professional people, company, activity, contact, and company
intelligence research

**Provider:** Crustdata

**Last verified against upstream documentation:** 2026-08-07

## Product Boundary

Crustdata is a separate OpenContext connector with connector ID `crustdata` and
`crustdata_*` tools. It is not the official LinkedIn connector. LinkedIn URLs may appear
as source identifiers inside Crustdata records, but the provider and provenance remain
`crustdata`.

The connector supports professional research workflows only when the deployment has a
reviewed Crustdata contract, a purpose allowlist, and a provider-credit ceiling.

## Implemented Surface

- People search and exact/batch lookup.
- Company search and exact/batch lookup.
- Company people listings.
- Capability-gated person posts and activity-aware people search.
- Capability-gated public post reactors/comments.
- Capability-gated business-email enrichment.
- Capability-gated live profile refresh.
- Capability-gated single/batch company headcount history, disabled for the current
  adapter until Crustdata documents the required dated time-series endpoint.

## Key Controls

- Required key: `CRUSTDATA_API_KEY`.
- Required review: `CRUSTDATA_CONTRACT_REVIEW_ID`.
- Required purpose controls: `CRUSTDATA_ALLOWED_PURPOSES` and
  `CRUSTDATA_DEFAULT_PURPOSE`.
- Required cursor secret: `CRUSTDATA_CURSOR_SECRET`.
- Required cost ceiling: `CRUSTDATA_DEFAULT_MAX_PROVIDER_CREDITS` or a lower
  per-call `max_provider_credits`.
- If official LinkedIn is enabled in the same deployment, require
  `LINKEDIN_CRUSTDATA_ISOLATION_APPROVED=true`.

## Future Implementation Rule

Keep Crustdata-specific docs in this folder. Keep official LinkedIn docs in
`docs/connectors/linkedin`. Any shared professional-data normalization details may stay in
source implementation notes, but public connector docs must preserve the separate connector
IDs, tool prefixes, credentials, and provenance.

See [README.md](README.md) for endpoint mapping, setup, data controls, verification status,
and upstream references. The broader original professional-research analysis remains in
the LinkedIn plan until it is fully split into connector-specific release plans.
