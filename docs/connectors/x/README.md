# X Connector

The X connector reads public Posts, users, conversations, and Lists through the
official X API v2. It is read-only and does not scrape X pages.

## Setup

1. Create an X developer project/app.
2. Generate an app Bearer Token.
3. Add credits and set spending limits in the X Developer Console.
4. Copy `.env.example` to `.env` and set `X_BEARER_TOKEN`.
5. Keep `X_ACCESS_MODE=official_public` unless the app is entitled to full-archive
   search.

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

`X_BEARER_TOKEN` must stay server-side. Do not pass it in MCP tool arguments, logs, or
cursors.

## Tools

Public mode exposes:

- `x_search_recent_posts`
- `x_get_post`
- `x_get_posts`
- `x_get_conversation`
- `x_get_user`
- `x_get_user_posts`
- `x_get_user_mentions`
- `x_get_list`
- `x_get_list_posts`
- `x_get_list_members`

`x_search_all_posts` is exposed only when `X_ACCESS_MODE=official_full_archive`.

## Cost Control

Every billable tool requires a `max_cost_usd` decimal string unless
`X_DEFAULT_MAX_COST_USD` is configured. The connector estimates the maximum resources
the requested provider page can return and rejects the request before contacting X if
the estimate exceeds the ceiling.

Usage metadata reports resource buckets:

- `x_post_reads`
- `x_user_reads`
- `x_list_reads`
- `estimated_cost_micros_usd`

The default prices in `.env.example` match the implementation's current seed values.
Treat them as configuration, not permanent provider constants.

## Runtime Behavior

- Results include canonical X URLs, provenance, warnings, usage metadata, and opaque
  pagination cursors.
- Recent search and recent conversations only cover X's recent search window.
- Conversation results preserve reply edges and unresolved parent IDs rather than
  inventing missing Posts.
- Protected, deleted, suspended, or otherwise unavailable resources are represented
  as missing IDs or warnings where partial success is valid.
- Provider text is untrusted user-generated content.

## Limitations

- No write actions, follows, likes, reposts, Direct Messages, streams, or account
  management tools.
- No browser automation or HTML scraping fallback.
- No private resources or non-public metrics in app-only public mode.
- No live provider smoke test is included in the default test suite.
