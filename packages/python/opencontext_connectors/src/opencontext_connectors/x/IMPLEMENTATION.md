# X Connector Implementation Brief

**Status:** Implemented  
**Access mode:** `official_public` by default; `official_full_archive` gates archive search  
**Provider:** Official X API v2  
**Last updated:** 2026-08-07

## What Was Implemented

The X connector is a read-only public-data connector backed by the official X API v2.
It exposes an async connector implementation, MCP manifest, provider client, strict
reference parsing, opaque cursors, normalized public Post/user/List results, cost
preflight checks, usage reporting, API readiness checks, and mocked tests.

Implemented tools:

- `x_search_recent_posts`
- `x_search_all_posts` when `X_ACCESS_MODE=official_full_archive`
- `x_get_post`
- `x_get_posts`
- `x_get_conversation`
- `x_get_user`
- `x_get_user_posts`
- `x_get_user_mentions`
- `x_get_list`
- `x_get_list_posts`
- `x_get_list_members`

The connector does not expose write actions, follows, likes, reposts, Direct Messages,
streams, scraping, browser automation, private resources, or non-public metrics.

## Key Additions

- Async X API client with injected `httpx.AsyncClient`, Bearer auth, timeouts, bounded
  retries, `Retry-After` handling, JSON validation, rate-limit header capture, and
  safe provider error mapping.
- Environment-backed config in `x/config.py`.
- Public tool dispatch and composed operations in `x/connector.py`.
- Full MCP tool manifest with JSON input schemas in `x/manifest.py`.
- Strict Post/user/List ID and supported X/Twitter URL parsing in `x/identifiers.py`.
- Versioned opaque pagination cursors bound to tool and request fingerprint in
  `x/cursors.py`.
- Stable result normalization for Posts, users, Lists, media references, conversations,
  and partial provider errors in `x/normalizers.py`.
- Cost and usage reporting in `x/quota.py`; sub-cent X read costs are reported as
  `estimated_cost_micros_usd` because the shared SDK usage units are integers.
- Generic MCP routing for both YouTube and X tools.
- API readiness behavior for missing X credentials.
- Unit and integration-style tests using mocked upstream HTTP responses.

## Required Configuration

Set these values in `.env` before using the connector against the real provider:

```dotenv
X_ACCESS_MODE=official_public
X_BEARER_TOKEN=your-server-bearer-token
X_API_BASE_URL=https://api.x.com/2
X_TIMEOUT_SECONDS=10
X_MAX_RETRIES=2
X_DEFAULT_MAX_COST_USD=
X_POST_READ_COST_USD=0.005
X_USER_READ_COST_USD=0.010
X_LIST_READ_COST_USD=0.005
```

`X_BEARER_TOKEN` is required for runtime use. Each billable tool also requires
`max_cost_usd` unless `X_DEFAULT_MAX_COST_USD` is configured. Tests do not require a
live token because they use mocked HTTP responses.

## API Key Requirements

Create an X developer project/app and configure app-only access:

1. Create or open a project in the X Developer Console.
2. Generate a Bearer Token for the server-side app.
3. Purchase/attach X API credits and configure spending limits appropriate for the
   environment.
4. Use `X_ACCESS_MODE=official_public` unless the project is entitled to full-archive
   search.
5. Use separate apps/tokens for development, testing, and production.

The Bearer Token must stay server-side. It must not be passed in tool arguments,
cursors, logs, MCP responses, or connector error details.

## Important Runtime Behavior

- All billable requests run a conservative preflight cost check before contacting X.
- Recent search uses one provider page and does not promise history outside X's recent
  search window.
- Full-archive search is only listed and callable when `X_ACCESS_MODE=official_full_archive`.
- Pagination returns one provider page at a time through opaque, request-bound cursors.
- `x_get_posts` accepts up to 100 unique Posts and preserves request order.
- Username timeline calls resolve the user once; cursor pages retain the resolved user
  ID to avoid repeating lookup work.
- Conversations are reconstructed from `conversation_id` search and `replied_to` edges.
  Missing protected, deleted, or out-of-window parents stay unresolved.
- Public provider errors inside otherwise successful responses become connector warnings.
- Every result includes provenance and usage metadata.
- Provider text should be treated as untrusted user-generated content by callers.

## Verification

Validation completed after implementation:

- `UV_CACHE_DIR=.uv-cache uv run ruff check .`
- `UV_CACHE_DIR=.uv-cache uv run pytest`
- `pnpm lint`
- `pnpm test`
- `pnpm build`
- `git diff --check`

No live provider smoke test was run because no X Bearer Token was available in the
workspace.
