# Crustdata Connector Implementation Brief

Crustdata is exposed as its own `crustdata` connector with `crustdata_*` MCP tools. It is
not presented as LinkedIn and does not use LinkedIn OAuth, cookies, browser automation, or
undocumented LinkedIn endpoints. The provider-neutral `shared.professional_data` package is
an internal normalization and policy layer only.

Implemented capabilities include structured people and company search, exact/batch
enrichment, company-person lookup, and separately gated professional posts, activity,
post-engager, business-contact, and live-refresh operations. Crustdata does not currently
advertise headcount history because its reviewed API surface does not provide the dated
series required by that contract.

Required server-side settings are `CRUSTDATA_ENABLED`, `CRUSTDATA_API_KEY`,
`CRUSTDATA_CONTRACT_REVIEW_ID`, `CRUSTDATA_ALLOWED_PURPOSES`,
`CRUSTDATA_DEFAULT_PURPOSE`, `CRUSTDATA_CURSOR_SECRET`, and a bounded
`CRUSTDATA_DEFAULT_MAX_PROVIDER_CREDITS`. Optional capabilities remain disabled until their
matching `CRUSTDATA_ENABLE_*` flag is explicitly set.

If both official LinkedIn and Crustdata connectors are enabled, the deployment must also set
`LINKEDIN_CRUSTDATA_ISOLATION_APPROVED=true` after reviewing credential, cache, provenance,
retention, and cross-source isolation.
