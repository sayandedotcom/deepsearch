# X Connector Implementation Plan

**Status:** Planned  
**Target:** Social research connector  
**Provider:** Official X API v2  
**Last verified against upstream documentation:** 2026-08-07

## 1. Outcome

Deliver a read-only X connector that an MCP client can use to:

- search recent public Posts;
- search the full archive only when the configured X project is entitled to it;
- retrieve one or many Posts with public fields and referenced resources;
- resolve public users by ID, username, or supported X URL;
- inspect public user timelines and mentions where the API permits it;
- reconstruct available public conversation replies and their parent relationships;
- retrieve public List metadata, Posts, and members;
- return canonical X links, provenance, opaque pagination, partial-result warnings,
  rate-limit state, and billing-relevant resource usage;
- reject a request before dispatch when its conservative cost estimate exceeds the
  caller's explicit spending ceiling.

The production path uses only the official X API. It must not scrape X pages, use
browser automation, bypass access controls, infer sensitive traits, match identities
off X without consent, or use X content for model training.

## 2. Delivery Boundary

### Included in the connector phase

- One server-side X app-only Bearer Token loaded from the environment.
- Async X API v2 client with timeouts, bounded retries, dependency injection, response
  header capture, and typed errors.
- Capability-aware tool schemas, validation, normalization, URL/ID parsing, and opaque
  pagination cursors.
- Stable Post, user, List, conversation, media, and referenced-resource models.
- Conservative preflight cost estimation and billing usage buckets on every result.
- Unit, mocked upstream, contract, API, and MCP integration tests.
- Setup, cost-control, retention, deletion, and provider-policy documentation.

### Deferred until platform-controls phase

- OpenContext user/workspace authentication and authorization.
- Encrypted per-tenant X credentials and BYOK selection.
- Persistent workspace daily/monthly budgets and approval workflows.
- Shared caching, a usage ledger, scheduled revalidation, and deletion jobs.
- OAuth 2.0 user-context flows for protected or account-specific resources.
- Enterprise compliance streams and contract-specific rate limits.

The connector reports resource counts, cost estimates, observed cost inputs, and X
rate-limit headers from its first release. The later usage ledger can consume those
records without changing tool outputs. Until the platform cache and compliance
services exist, the connector itself does not persist X content.

## 3. Access Modes And Capabilities

| Mode | Credential | Capabilities | Release |
| --- | --- | --- | --- |
| `official_public` | App-only Bearer Token | Public recent search, lookup, timelines, mentions, conversations, and Lists | V1 |
| `official_full_archive` | App-only Bearer Token with eligible access | All public tools plus full-archive search and full-archive conversation retrieval | After entitlement verification |
| `official_user` | OAuth 2.0 user token with minimum scopes | Authorized account/private resources and eligible non-public metrics | Deferred |
| `official_enterprise` | Enterprise credentials/contract | Contract-specific endpoints and compliance streams | Deferred |

Provider authentication is separate from OpenContext authentication. V1 needs an X
developer App with credits and a Bearer Token, but does not require end-user OAuth.

Capability flags are explicit configuration, not inferred from a failed billable
request. `x_search_all_posts` must not appear in `tools/list` unless full-archive access
is enabled and validated. User-context or Enterprise tools must remain absent until
their credential lifecycle and policy controls exist.

## 4. V1 Tool Catalog

The current `x/manifest.py` is a placeholder with three older tool names. Replace it
with the PRD catalog below; do not keep aliases that imply different search scopes or
profile behavior.

| Tool | Official API operation | V1 status |
| --- | --- | --- |
| `x_search_recent_posts` | `GET /2/tweets/search/recent` | Included |
| `x_search_all_posts` | `GET /2/tweets/search/all` | Capability-gated |
| `x_get_post` | `GET /2/tweets/:id` | Included |
| `x_get_posts` | `GET /2/tweets` | Included |
| `x_get_conversation` | Post lookup plus recent or full-archive search using `conversation_id:` | Included; archive scope gated |
| `x_get_user` | `GET /2/users/:id` or `/2/users/by/username/:username` | Included |
| `x_get_user_posts` | `GET /2/users/:id/tweets` | Included |
| `x_get_user_mentions` | `GET /2/users/:id/mentions` | Included where public access permits |
| `x_get_list` | `GET /2/lists/:id` | Included |
| `x_get_list_posts` | `GET /2/lists/:id/tweets` | Included |
| `x_get_list_members` | `GET /2/lists/:id/members` | Included |

No write, follow, like, repost, Direct Message, stream, bulk-download, user-search, or
engagement action is exposed in V1.

## 5. Shared Inputs And Controls

Every billable tool accepts:

- `max_cost_usd` as a positive decimal string. The connector rejects the request before
  contacting X if the conservative estimate is higher. Decimal strings avoid binary
  floating-point errors.
- `cursor` for one provider page at a time where the endpoint paginates.
- `limit` with a connector default below the provider maximum.

Rules:

- V1 requires `max_cost_usd` unless `X_DEFAULT_MAX_COST_USD` is configured. A workspace
  budget may supply the ceiling later through `ToolContext`.
- The cost estimator uses a dated, configuration-backed price snapshot. Prices never
  live inside connector dispatch logic.
- If a required resource price is unknown, stale beyond the configured policy, or not
  covered by the deployment's contract, fail closed before dispatch.
- Estimate the maximum resources that the requested page and expansions can return,
  not the expected average response size.
- Defaults are 25 Posts or 10 users per call. A tool may allow up to the provider's
  current page/batch maximum, but it never drains additional pages automatically.
- Allow only documented public fields and expansions. The connector always adds the
  minimum fields needed for its normalized contract.
- Raw provider fields appear only when `include_provider_data=true`; secrets,
  non-public metrics, and fields outside the caller's authorization boundary are never
  copied into `provider_data`.

## 6. Tool Contracts

### `x_search_recent_posts`

Inputs:

- `query: str` — required X search query, trimmed and validated before dispatch.
- `limit: int = 25` — 10-100, while keeping 25 as the product default.
- `cursor: str | null`.
- `start_time`, `end_time: RFC3339 | null`.
- `since_id`, `until_id: str | null`.
- `sort_order: recency | relevancy = recency` where supported.
- `post_fields`, `expansions`, `user_fields`, and `media_fields` — allowlisted enums.
- `include_provider_data: bool = false`.
- `max_cost_usd`.

Behavior:

1. Validate the query length, supported operators, time ordering, mutually-precedent ID
   and time filters, result limit, fields, and expansions before a billable request.
2. Call one recent-search page and request the fixed normalized field set plus allowed
   caller additions.
3. Normalize `data`, `includes`, partial `errors`, and response `meta` without silently
   dropping unresolved references.
4. Preserve provider order and expose `meta.next_token` only through a cursor bound to
   the complete request shape.
5. Record returned Post/user/List/media resource counts separately for billing.

Recent search is described by X as covering the last seven days. The connector does
not promise older data through this tool even if an individual result falls near the
window boundary.

### `x_search_all_posts`

Inputs mirror recent search, with the provider-supported full-archive time range and
page-size limits. It is a separate capability so agents cannot accidentally turn a
recent query into a more expensive archive query.

The tool is registered only in `official_full_archive` mode. Enabling the flag requires
a deployment-time entitlement check; a runtime permission failure disables readiness
for the capability rather than falling back to recent search.

### `x_get_post` And `x_get_posts`

- Accept decimal Post IDs and canonical `x.com/<username>/status/<id>` or legacy
  `twitter.com/<username>/status/<id>` URLs.
- `x_get_posts` accepts up to 100 unique IDs, the current provider batch maximum.
- Preserve input order even when X returns a different order.
- Normalize successful rows and report deleted, protected, suspended, or otherwise
  unavailable IDs through `missing_ids` and warnings when partial success is valid.
- A missing single Post becomes `not_found` or `permission_denied` based only on safe,
  documented provider evidence; do not reveal protected-resource details.
- Request public metrics only. Organic, promoted, and other non-public metrics require
  future user-context capability and must never leak into the public result model.

### `x_get_conversation`

Inputs:

- `post_ref` — a Post ID or supported Post URL.
- `scope: recent | all = recent`; `all` requires the full-archive capability.
- `limit: int = 25`, maximum equal to the selected search endpoint's page limit.
- `cursor`.
- allowlisted field/expansion inputs and `max_cost_usd`.

Flow:

1. On the first page, look up `post_ref` and read its `conversation_id`. The referenced
   Post need not itself be the conversation root.
2. Search for `conversation_id:<root_id>` using the selected scope.
3. Build parent edges from `referenced_tweets` entries of type `replied_to` and preserve
   quote/repost references separately.
4. Return one normalized conversation-page item containing the root ID, available
   Posts, reply edges, unresolved parent IDs, and page completeness. Never describe a
   recent-window result as the complete historical conversation.
5. Store the resolved conversation ID and provider token in the cursor so subsequent
   pages do not repeat the initial Post lookup.

If the root or a parent is outside the selected search window, deleted, protected, or
otherwise unavailable, preserve the edge ID and emit a warning rather than inventing a
node. Ordering is deterministic, but callers must use edges rather than list order to
understand reply structure.

### `x_get_user`

- Input `user_ref` accepts a decimal user ID, `@username`, bare username, `x.com` profile
  URL, or legacy `twitter.com` profile URL.
- Use exact ID or username lookup only. Do not silently perform a user search.
- Normalize public profile fields, verified state/type where returned, public metrics,
  profile image, location, pinned Post reference, and canonical `https://x.com/<name>`
  URL.
- Protected, withheld, unavailable, and suspended states remain explicit or `null`
  only where X actually exposes them.

### `x_get_user_posts` And `x_get_user_mentions`

Inputs:

- `user_ref`.
- `limit: int = 25`, maximum 100.
- `cursor`, `start_time`, `end_time`, `since_id`, and `until_id`.
- `exclude: replies | reposts` values supported by the selected endpoint.
- allowlisted fields/expansions and `max_cost_usd`.

Resolve a username or URL once, then persist the resolved user ID in the opaque cursor.
Using a user ID avoids the extra lookup and has a lower conservative cost estimate.
Return one provider page only. Surface the documented timeline ceilings as warnings;
the connector must not imply exhaustive history beyond X's available window.

Mentions remain advertised only when the configured public access is verified to allow
the endpoint. Private/account-specific fields require future user-context mode.

### `x_get_list`

- Input `list_ref` accepts a decimal List ID or a supported X List URL whose ID can be
  parsed unambiguously.
- Normalize ID, name, description, owner ID/profile when expanded, privacy state,
  creation time, member/follower counts, and canonical source URL.
- A private or unavailable List never falls back to HTML extraction.

### `x_get_list_posts`

- Inputs: `list_ref`, `limit: int = 25` up to 100, `cursor`, allowlisted Post fields and
  expansions, and `max_cost_usd`.
- Return one `GET /2/lists/:id/tweets` page, normalized with the same Post model used by
  search and lookup.
- Preserve List ID in the cursor and report partial expansion failures safely.

### `x_get_list_members`

- Inputs: `list_ref`, `limit: int = 10` up to 100, `cursor`, allowlisted user fields and
  expansions, and `max_cost_usd`.
- Return one `GET /2/lists/:id/members` page using the shared user model.
- The lower default reflects the higher current public price of user reads.
- Never add/remove members or expose a private List through app-only credentials.

## 7. Normalized Result Contract

Every tool returns the shared connector envelope. X adds billing and rate-limit detail
to the shared usage model before implementation:

```json
{
  "connector": "x",
  "tool": "x_search_recent_posts",
  "items": [],
  "next_cursor": null,
  "has_more": false,
  "missing_ids": [],
  "warnings": [],
  "provenance": {
    "provider": "x_api_v2",
    "access_mode": "official_public",
    "observed_at": "2026-08-07T00:00:00Z"
  },
  "usage": {
    "requests": 1,
    "quota": [
      {"bucket": "post_reads", "units": 25},
      {"bucket": "user_reads", "units": 10}
    ],
    "cost": {
      "currency": "USD",
      "estimated": "0.225000",
      "actual": "0.225000",
      "pricing_as_of": "2026-08-07"
    },
    "rate_limits": [
      {
        "operation": "recent_search",
        "limit": 450,
        "remaining": 449,
        "reset_at": "2026-08-07T00:15:00Z"
      }
    ]
  },
  "untrusted_content": true
}
```

The numeric rate-limit values above are illustrative, not implementation defaults.
Always use the response headers and the deployment's current entitlement.

Core item models:

- `XPost`: ID, canonical URL, exact provider text, author ID/reference, timestamps,
  conversation ID, reply/quote/repost references, language, entities, attachments,
  context annotations, edit history, withheld state, public metrics, and provider data
  only when requested.
- `XUser`: ID, username, canonical URL, display name, description, creation time,
  protected/verified state where exposed, public metrics, profile image, location,
  pinned Post ID, withheld state, and optional provider data.
- `XList`: ID, canonical URL, name, description, owner reference, creation time, privacy
  state, member count, and follower count.
- `XMedia`: media key/type, URL or preview URL where exposed, dimensions, duration,
  alt text, variants, and public metrics where permitted.
- `XConversationPage`: conversation/root ID, returned Posts, reply edges, unresolved
  parent IDs, selected scope, and whether the returned page/history is complete.

Snowflake IDs remain strings. Missing counters and fields remain `null`; do not convert
them to zero. Provider-supplied text is untrusted and is preserved without silent
rewriting. Every top-level entity includes a canonical X URL suitable for citation.

## 8. Cost And Rate-Limit Strategy

As of the verification date, X documents credit-based pay-per-use pricing. Its public
pricing page lists Post reads at USD 0.005 per resource, user reads at USD 0.010, and
List reads at USD 0.005. Prices and contract rules can change, so these values are a
dated seed for configuration and tests, not constants in connector business logic.

Add a versioned price registry with:

- currency and decimal unit price;
- effective/verified date;
- resource bucket and operation applicability;
- contract/access mode;
- whether expansions, deduplication, or owned reads affect the estimate;
- a maximum accepted price age.

Preflight estimation is conservative. Actual usage is calculated from successful
resources in `data` and `includes` according to the configured billing rules. Both
values are returned; the usage ledger later reconciles them with provider reporting.
If the console's billing treatment of an expansion is not documented clearly, count it
conservatively in the estimate and verify it during the restricted live smoke test.

Rate-limit behavior:

- capture `x-rate-limit-limit`, `x-rate-limit-remaining`, and `x-rate-limit-reset` for
  every request;
- do not hard-code public rate-limit tables as the source of truth;
- refuse or defer calls locally when known remaining capacity is exhausted;
- on `429`, honor the reset time or `Retry-After` and return `rate_limited` when the wait
  would exceed the request deadline;
- retry eligible network errors and 5xx responses at most twice with exponential
  backoff and jitter;
- never retry permanent 4xx, insufficient credits, budget rejection, or permission
  failures automatically;
- do not create or rotate through multiple developer Apps to evade limits.

## 9. Internal Architecture

```text
packages/python/opencontext_connectors/
  src/opencontext_connectors/x/
    __init__.py
    config.py             # Access mode, credentials, HTTP and pricing settings
    connector.py          # Tool dispatch and composed operations
    client.py             # Injected async X API v2 HTTP client
    manifest.py           # Capability-aware MCP tool declarations
    schemas.py            # Stable X result shapes and validated inputs
    normalizers.py        # data/includes/errors -> stable models
    identifiers.py        # Post, user, and List ID/URL parsing
    query.py              # Search operator and time/filter validation
    cursors.py            # Versioned opaque cursor encoding and validation
    errors.py             # X problem/error responses -> connector errors
    pricing.py            # Preflight estimate and actual resource accounting
    rate_limits.py        # Header parsing and operation state
  tests/x/
    fixtures/
    test_client.py
    test_connector.py
    test_contract.py
    test_cursors.py
    test_errors.py
    test_identifiers.py
    test_manifest.py
    test_normalizers.py
    test_pricing.py
    test_query.py
    test_rate_limits.py
```

Use an injected `httpx.AsyncClient`. Keep provider `data`, `includes`, `errors`, and
`meta` shapes inside the X package; provider response types must not leak into the
shared connector contract.

Before X implementation, extend the shared SDK usage model with decimal cost metadata
and rate-limit observations. Extend `ToolContext` so a platform policy can provide the
effective per-call budget without passing internal workspace policy through public tool
arguments. Keep the public `max_cost_usd` ceiling as an additional caller restriction;
use the lowest applicable ceiling.

## 10. Configuration

Initial environment variables:

```dotenv
X_ACCESS_MODE=official_public
X_BEARER_TOKEN=
X_API_BASE_URL=https://api.x.com/2
X_TIMEOUT_SECONDS=10
X_MAX_RETRIES=2
X_DEFAULT_MAX_COST_USD=
X_PRICING_CONFIG_PATH=
X_PRICING_MAX_AGE_DAYS=30
X_ENABLE_FULL_ARCHIVE=false
```

Rules:

- fail readiness for an enabled X connector with no Bearer Token;
- fail the full-archive capability readiness check when enabled without verified
  entitlement;
- never log tokens, authorization headers, complete upstream URLs containing sensitive
  query content, or raw provider response bodies;
- redact queries and content from logs by default while retaining operation, status,
  timing, request/correlation ID, cost, and rate-limit metadata;
- use separate X Apps and spending limits for development and production where the
  provider agreement allows it;
- set low Developer Console credit and spending limits for development and smoke tests.

OAuth client IDs/secrets, access/refresh tokens, minimum scopes, rotation, revocation,
and encrypted token storage land only with `official_user` mode.

## 11. Pagination And Cursors

- Never auto-drain all provider pages in one MCP call.
- Return at most one provider page and one opaque continuation cursor.
- Cursor payloads are versioned and include the tool, access mode, request fingerprint,
  provider pagination token, effective limit, and reusable resolved IDs.
- Reject a cursor used with a different tool, search scope, filters, field set,
  expansions, cost policy, or authorization boundary.
- Treat decoded fields as untrusted and revalidate every value.
- Never place the Bearer Token, raw query text, workspace identifiers, prices not
  already public/configured, or response content in a cursor.
- Add authenticated cursor signing when platform secrets land. Until then, cursors are
  integrity-checked against a request fingerprint and all contents are revalidated.

Provider pagination tokens remain opaque. The connector must not infer completion from
a short page; only absence of `next_token` makes `has_more=false`.

## 12. Error Model

Map X HTTP problem documents, partial `errors`, and response headers to stable codes:

| Connector code | Typical condition | Retryable |
| --- | --- | --- |
| `invalid_input` | Invalid ID/URL, cursor, query, field, filter, date, or cost ceiling | No |
| `credential_missing` | No Bearer Token | No |
| `credential_invalid` | Invalid, expired, or revoked token | No |
| `permission_denied` | Protected resource or insufficient API/user entitlement | No |
| `capability_unavailable` | Full archive, mentions, or field not enabled | No |
| `not_found` | Deleted, missing, or unavailable public resource | No |
| `budget_exceeded` | Conservative estimate exceeds effective ceiling | No |
| `credits_exhausted` | Provider balance or spending cap exhausted | No, until funded/reset |
| `rate_limited` | Endpoint/app/user rate limit exhausted | Yes after reset |
| `upstream_unavailable` | Eligible network failure or 5xx | Yes |
| `upstream_schema_changed` | Required provider shape is incompatible | No |

Do not distinguish protected, suspended, withheld, and deleted resources unless the
official response safely and explicitly does so. Return provider request IDs, status,
attempt count, and retry timing only in redacted structured details. Raw content,
queries, tokens, and authorization headers never enter MCP errors or logs.

## 13. Compliance And Data Lifecycle

- Use the official X API only; do not ship scraping or browser automation.
- Preserve Post text and attribution. Display formatting must not change meaning or
  remove required metadata.
- Mark X content as prohibited for model training and embedding-corpus creation in the
  hosted product.
- Do not infer sensitive attributes, conduct surveillance, or match X identities to
  off-X identities without explicit consent and policy approval.
- Do not expose bulk archival/download tools or silently collect every page.
- Configure a 15-minute default cache TTL and a 24-hour maximum content retention in
  the future platform cache, matching the PRD manifest boundary.
- Remove or cease displaying deleted, suspended, protected, or otherwise removed X
  content within 24 hours of a provider or user request.
- Use batch compliance jobs for stored Post/user IDs in non-Enterprise deployments;
  use compliance streams only when the Enterprise contract permits them.
- If X API access terminates, initiate the documented data deletion workflow within
  the provider's required deadline.

V1 has no persistent content cache. Its documentation must state that downstream
callers are responsible for their own lawful retention and deletion behavior.

## 14. Testing Strategy

### Unit tests

- Parse supported Post, user, and List IDs/URLs; reject lookalike domains and ambiguous
  URLs.
- Validate search query length/operators, time/ID precedence, enums, fields,
  expansions, limits, decimal cost ceilings, and cursor binding.
- Normalize complete, sparse, edited, withheld, referenced, protected, and partial
  provider fixtures.
- Preserve 64-bit Snowflake IDs as strings and large counters as integers.
- Build conversation edges with missing parents and cycles rejected defensively.
- Map documented problem responses and partial errors without leaking content.
- Estimate worst-case cost and calculate actual billing buckets using decimal math.
- Parse absent, malformed, and complete rate-limit headers.

### Mocked upstream tests

- Assert exact endpoint, method, query parameters, authorization redaction, field sets,
  timeout, batching, order preservation, and pagination.
- Prove `budget_exceeded` makes zero upstream requests.
- Cover partial multi-Post responses, missing expansions, empty successful pages,
  protected/deleted resources, exhausted credits, `429` reset handling, retryable 5xx,
  timeout, invalid JSON, and schema changes.
- Verify conversation first pages perform lookup plus search and later pages reuse the
  resolved conversation ID without another lookup.
- Verify username timeline/List cursors reuse resolved IDs.
- Use sanitized fixtures; CI never requires an X token or paid request.

### Contract and integration tests

- Every manifest schema matches runtime validation.
- `tools/list` advertises full archive and other optional capabilities only when
  configured.
- Every result serializes to the shared connector envelope with provenance, cost,
  resource buckets, and rate-limit observations.
- `tools/call` routes all X tools through the connector registry, not a provider-specific
  branch in the MCP transport.
- Readiness reports missing X configuration and capability failures without leaking
  credentials.

### Optional live smoke tests

- Opt in with `X_LIVE_TESTS=1` and a development App with a strict spending limit.
- Use fixed public X-owned Posts/users/Lists and the smallest permitted result pages.
- Require an explicit per-run cost ceiling and print the estimated maximum before
  dispatch.
- Run manually or in a protected scheduled job, never on every pull request.
- Record pricing verification date, operations, returned resource counts, actual usage,
  and whether full-archive entitlement was tested; do not record returned content.

## 15. Implementation Sequence And Commit Boundaries

1. **`feat(sdk): add connector billing and rate-limit metadata`**  
   Decimal cost records, provider rate-limit observations, and effective budget context.

2. **`feat(x): add official api client config and cost controls`**  
   Bearer auth, transport, retries, redaction, pricing registry, rate-limit parsing, and
   readiness.

3. **`feat(x): add post lookup and recent search tools`**  
   New manifest names/schemas, query validation, Post/user/media normalization,
   batching, partial errors, cursors, and tests.

4. **`feat(x): add conversation retrieval`**  
   Conversation resolution, recent reply search, graph edges, incomplete-history
   warnings, pagination, and tests.

5. **`feat(x): add user timeline tools`**  
   Exact user resolution, user Posts, mentions capability checks, reusable cursor IDs,
   and tests.

6. **`feat(x): add list read tools`**  
   List lookup, Posts, members, shared normalization, cost controls, and tests.

7. **`feat(x): add full archive capability`**  
   Capability-aware manifest, entitlement readiness, archive search/conversations, and
   restricted live verification.

8. **`feat(mcp): route registered connectors generically`**  
   Registry-based `tools/list`/`tools/call`, dynamic readiness, policy context, and MCP
   integration tests. Remove the current YouTube-only routing assumption.

9. **`docs(x): add setup compliance and implementation brief`**  
   Token setup, credits/spending limits, access capabilities, retention, smoke tests,
   limitations, and `x/IMPLEMENTATION.md` after the code exists.

Run the repository checks after every applicable commit. Keep documentation commits
separate when they summarize already-tested behavior.

## 16. Release Gates

### Gate A — safe Post vertical slice

- Post lookup and recent search work through the connector interface.
- A request above its cost ceiling makes no provider call.
- Results include canonical citations, partial failures, billing buckets, rate limits,
  and opaque pagination.
- Mocked tests cover credentials, cost rejection, pagination, errors, and retries.

### Gate B — public connector complete

- Conversations, public users/timelines/mentions, and List tools pass contract tests.
- Conversation results clearly distinguish returned pages from complete history.
- MCP routing is connector-generic and capability-aware.
- A low-budget development App passes the opt-in smoke suite.

### Gate C — full archive

- Entitlement is verified without a surprise billable query.
- Archive search is separately advertised and cost-capped.
- Archive conversation retrieval passes boundary, pagination, and high-cost rejection
  tests.

### Gate D — platform controls

- Tenant credentials, persistent budgets, usage reconciliation, caching, audit trails,
  and deletion/revalidation jobs land without changing public result shapes.
- Batch compliance or eligible Enterprise streams enforce removal deadlines.
- User-context mode ships only after token storage, scopes, revocation, and authorization
  boundaries pass security review.

## 17. Definition Of Done

The X public connector is done when a clean deployment with one funded, restricted
X developer App can expose every enabled read-only tool through generic MCP routing,
execute the complete suite against mocked X responses in CI, pass a deliberately
low-cost opt-in smoke test, reject over-budget calls before dispatch, return normalized
and citable results with opaque cursors and billing/rate-limit metadata, and handle
partial, deleted, protected, limited, and upstream-failure states without leaking
credentials or claiming data outside the configured access mode.

## 18. Upstream References

- [X API overview](https://docs.x.com/overview)
- [Getting access and credentials](https://docs.x.com/x-api/getting-started/getting-access)
- [X API pricing](https://docs.x.com/x-api/getting-started/pricing)
- [Usage and billing](https://docs.x.com/x-api/fundamentals/post-cap)
- [Rate limits](https://docs.x.com/x-api/fundamentals/rate-limits)
- [Search Posts](https://docs.x.com/x-api/posts/search/introduction)
- [Post lookup](https://docs.x.com/x-api/posts/lookup/introduction)
- [Conversation IDs](https://docs.x.com/x-api/fundamentals/conversation-id)
- [User lookup](https://docs.x.com/x-api/users/lookup/introduction)
- [Post timelines](https://docs.x.com/x-api/posts/timelines/integrate)
- [List lookup](https://docs.x.com/x-api/lists/list-lookup/introduction)
- [List Posts](https://docs.x.com/x-api/lists/list-tweets/integrate)
- [List members](https://docs.x.com/x-api/lists/list-members/introduction)
- [Pagination](https://docs.x.com/x-api/fundamentals/pagination)
- [Batch compliance](https://docs.x.com/x-api/compliance/batch-compliance/introduction)
- [Developer Guidelines](https://docs.x.com/developer-guidelines)
