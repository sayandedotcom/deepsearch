# LinkedIn Official Implementation Brief

## Implemented

- Safe-disabled `LinkedInConfig` with explicit access modes, display approval, Community
  Management approval, organization allowlists, API version, retries, and cursor policy.
- Injected `LinkedInTokenProvider` contract and an explicitly gated local static-token
  implementation.
- Async official API client with bearer authentication, `Linkedin-Version`, Rest.li headers,
  bounded transient retries, typed errors, and optional observed rate-limit metadata.
- `linkedin_get_me` through OIDC `userinfo`, returning only documented lite claims actually
  present.
- Organization ACL listing with approved-state and deployment-allowlist filtering.
- Exact organization lookup only after a current role check and allowlist check.
- HMAC-signed, expiring, filter-bound pagination cursors.
- MCP registry, dispatch, readiness, mocked upstream tests, and isolation gating from the
  separate Crustdata connector.

## Important Credentials And Flags

- `LINKEDIN_ENABLED` and `LINKEDIN_REMOTE_MCP_DISPLAY_APPROVED` must both be true.
- Local-only token use requires both `LINKEDIN_ALLOW_STATIC_TOKEN=true` and
  `LINKEDIN_STATIC_ACCESS_TOKEN`.
- Community tools require an approved community access mode,
  `LINKEDIN_COMMUNITY_MANAGEMENT_APPROVED=true`, at least one
  `LINKEDIN_ALLOWED_ORGANIZATION_IDS` value, and a 32-character-or-longer
  `LINKEDIN_CURSOR_SECRET`.
- `LINKEDIN_API_VERSION` is explicit because Marketing API versions are monthly and sunset.

`LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, and `LINKEDIN_REDIRECT_URI` are reserved for
the platform OAuth connection flow. That production token lifecycle is not implemented in
the connector package yet.

## Not Yet Implemented

- Organization posts, social metadata, comments, reactions, and analytics.
- Hosted OAuth callback/token encryption/refresh/revocation.
- Persistent retention, revalidation, and deletion jobs.
- Any public person search, sales enrichment, contact discovery, write action, or scraping.

## Verification

Mocked tests cover OIDC headers/normalization, optional claims, organization ACL filtering,
signed cursors, exact role-before-lookup behavior, purpose enforcement, safe-disabled config,
and local static-token gating. No live LinkedIn smoke test has been run because no approved
credentials or organization were provided.
