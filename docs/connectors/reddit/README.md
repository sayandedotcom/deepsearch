# Reddit Connector

The Reddit connector provides read-only access to approved public Reddit data through the
official OAuth Data API. It supports post search and lookup, comment lookup and tree
traversal, community discovery and listings, public profiles, and capability-gated user
history.

It does not scrape Reddit pages, call undocumented endpoints, use archive providers as a
fallback, search comments, or expose write/moderation actions.

## Access Requirements

Reddit requires OAuth and may require application review or a separate agreement depending
on the use case. Creating credentials or successfully retrieving a token is not evidence
that commercial or research use is approved.

Before enabling the connector:

1. Obtain a confidential Reddit OAuth client approved for the intended deployment and use.
2. Review the current Reddit Developer Terms and Data API Terms.
3. Choose a descriptive User-Agent identifying OpenContext, its version, and an operator
   contact or Reddit account.
4. Set `REDDIT_API_ACCESS_APPROVED=true` only after that review/approval is complete.

The connector uses the application-only `client_credentials` flow. It does not need or
accept a Reddit username or password.

## Configuration

```dotenv
REDDIT_ACCESS_MODE=official_public
REDDIT_CLIENT_ID=your-client-id
REDDIT_CLIENT_SECRET=your-client-secret
REDDIT_USER_AGENT=linux:opencontext:0.1.0 (by /u/your-operator-account)
REDDIT_API_BASE_URL=https://oauth.reddit.com
REDDIT_TOKEN_URL=https://www.reddit.com/api/v1/access_token
REDDIT_TIMEOUT_SECONDS=10
REDDIT_MAX_RETRIES=2
REDDIT_API_ACCESS_APPROVED=true
REDDIT_ENABLE_USER_HISTORY=false
```

Use `official_public` for an approved public-read deployment. Use
`official_commercial` only when the deployment has the corresponding written approval or
agreement. Keep client secrets server-side and use separate approved clients for development
and production when Reddit permits it.

The connector fails readiness when credentials are missing, the User-Agent is not
descriptive, access has not been acknowledged as approved, or configuration is invalid.

## Tools

Always exposed:

- `reddit_search_posts`
- `reddit_get_post`
- `reddit_get_posts`
- `reddit_get_comment`
- `reddit_get_post_comments`
- `reddit_get_more_comments`
- `reddit_search_communities`
- `reddit_get_community`
- `reddit_list_community_posts`
- `reddit_get_user`

When `REDDIT_ENABLE_USER_HISTORY=true`:

- `reddit_list_user_posts`
- `reddit_list_user_comments`

Enable user history only after verifying that the approved application-only client may use
those endpoints. The tools return bounded live listings, not complete account histories.

`reddit_search_comments` is deliberately unavailable because Reddit's documented Data API
does not provide public comment search. The connector will not emulate it by scraping or
bulk-crawling threads.

## Pagination And Comment Trees

Normal Reddit listings return one provider page and an opaque `next_cursor`. A cursor is
bound to the original tool, filters, limit, access mode, and content-safety setting.

Comment trees are different: one response can contain several independent `more` branches.
`reddit_get_post_comments` therefore returns a continuation cursor on each unresolved branch.
Pass one branch cursor to `reddit_get_more_comments`. Raw `children` or `link_id` inputs are
not accepted, and expansion calls are serialized as required by Reddit's endpoint.

## Rate Limits And Usage

Results report:

- Data API request count;
- OAuth token request count;
- parsed `X-Ratelimit-Used`, `X-Ratelimit-Remaining`, and `X-Ratelimit-Reset` observations.

The client reuses an OAuth token until shortly before expiry, coalesces concurrent refreshes,
and retries eligible network/5xx/429 failures within the configured limit. It never rotates
clients to evade provider limits.

Reddit currently documents 100 queries per minute per OAuth client ID for eligible free Data
API usage, averaged over a ten-minute window. Treat response headers and the deployment's
agreement as authoritative because provider limits can change.

## Content And Retention

- Provider text is returned as untrusted content with canonical Reddit attribution.
- Over-18 posts and communities are filtered unless `include_over_18=true`; provider access
  controls still apply.
- Deleted or removed content is represented only as returned by the live API and is never
  reconstructed.
- The connector does not persist Reddit content.
- Downstream systems must honor Reddit's approved-use, attribution, security, deletion, and
  retention requirements. De-identification does not replace deletion.
- Reddit User Content must not be used for model training without the permissions required
  by Reddit's terms and the applicable rightsholders.

## Verification

Automated tests use mocked OAuth and Data API responses and do not require Reddit credentials.
Run:

```bash
UV_CACHE_DIR=.uv-cache uv run ruff check .
UV_CACHE_DIR=.uv-cache uv run pytest
pnpm lint
pnpm test
pnpm build
```

Live smoke tests should use a dedicated approved development client, stable public
Reddit-owned resources, and the smallest practical fixed request set. Do not store returned
User Content in smoke-test artifacts.

## References

- [Reddit Data API Wiki](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki)
- [Reddit Data API Terms](https://redditinc.com/policies/data-api-terms)
- [Reddit Developer Terms](https://redditinc.com/policies/developer-terms)
- [OAuth Data API reference](https://www.reddit.com/dev/api/oauth)
- [Implementation plan](./plan.md)
