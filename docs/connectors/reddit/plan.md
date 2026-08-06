# Reddit Connector Implementation Plan

**Status:** Implemented  
**Target:** Phase 2 social research connector  
**Provider:** Official Reddit Data API over OAuth 2.0  
**Last verified against upstream documentation:** 2026-08-07

## 1. Outcome

Deliver a read-only Reddit connector that an MCP client can use to:

- search public posts across Reddit or within one subreddit;
- retrieve one or many public posts by fullname, base-36 ID, or supported Reddit URL;
- retrieve a public comment and its documented post/parent relationships;
- read a post's available comment tree and explicitly expand omitted comment branches;
- search for communities and retrieve public subreddit metadata;
- list public posts for a subreddit using Reddit's supported sorts;
- retrieve a public user profile and list the user's publicly available posts or comments;
- return canonical Reddit links, attribution, provenance, opaque pagination, partial-result
  warnings, request usage, and observed rate-limit state.

The production path uses only Reddit's official OAuth Data API. It must not scrape Reddit
HTML or undocumented endpoints, bypass quarantines or access controls, use Pushshift or a
similar archive as a silent fallback, promise complete historical coverage, reconstruct
deleted content, infer sensitive traits, or use Reddit User Content for model training
without the express permission required by Reddit's terms and the applicable rightsholders.

## 2. Delivery Boundary

### Included in the connector phase

- One approved server-side Reddit OAuth client loaded from the environment.
- Application-only OAuth token acquisition using `client_credentials`, in-memory token
  reuse until shortly before expiry, and single-flight refresh.
- A required, descriptive User-Agent that identifies OpenContext, its version, and an
  operator contact/account.
- Async Data API client with timeouts, bounded retries, dependency injection, response
  header capture, safe logging, and typed errors.
- Exact post, comment, community, and user identifier/URL parsing.
- Capability-aware JSON schemas, normalization, listing cursors, and comment-tree
  continuation tokens.
- Unit, mocked upstream, contract, API, and MCP integration tests.
- Request and rate-limit observations on every result.
- Setup, approved-use, attribution, retention, deletion, and limitations documentation.

### Deferred until platform-controls phase

- OpenContext user/workspace authentication and authorization.
- Encrypted per-tenant Reddit credentials and BYOK selection.
- User-context authorization-code OAuth and refresh-token storage.
- Persistent per-client rate-limit state, usage ledgers, shared caching, and deletion jobs.
- Moderator, private-community, saved, voted, subscribed, messaging, or account-specific data.
- Write actions such as posting, commenting, voting, saving, moderation, or subreddit changes.
- Contract-specific commercial or research access beyond the deployment's approved grant.

The V1 connector does not persist Reddit content. It reports enough provenance, thing IDs,
request counts, and rate-limit metadata for later platform services to enforce revalidation
and deletion without changing tool result shapes.

## 3. Access Approval And Modes

Reddit authentication is not, by itself, permission to deploy every use case. Before live
implementation testing, the operator must confirm that Reddit has approved the OAuth client
and that the intended non-commercial, commercial, or research use is permitted by the
current Developer Terms, Data API Terms, and any separate agreement.

| Mode | Credential/approval | Capabilities | Release |
| --- | --- | --- | --- |
| `official_public` | Approved confidential OAuth client and permitted public-read use | Public read tools allowed for that client | V1 |
| `official_commercial` | OAuth client plus written commercial agreement/approval | The same read tools within the agreement | Capability-gated |
| `official_user` | Authorization-code OAuth token with minimum scopes | Eligible user-authorized/private resources | Deferred |
| `official_moderator` | User OAuth plus subreddit permissions | Eligible moderation resources/actions | Deferred |

Provider authentication is separate from OpenContext authentication. V1 uses a server-side
confidential client and an application-only bearer token; it never asks for a Reddit username
or password. A token is sent only to `https://oauth.reddit.com`, while token acquisition uses
`https://www.reddit.com/api/v1/access_token`.

The connector must fail readiness when credentials are missing, the User-Agent is still a
placeholder, or the configured access mode has not been acknowledged as approved for the
deployment. It must not infer approval from a successful token request.

## 4. V1 Tool Catalog

Replace the current placeholder manifest. In particular, remove
`reddit_search_comments`: the documented Data API exposes post search but no public comment
search operation. Do not emulate comment search by scraping, undocumented GraphQL calls,
bulk thread crawling, or an unapproved archive provider.

| Tool | Official Data API operation | V1 status |
| --- | --- | --- |
| `reddit_search_posts` | `GET [/r/{subreddit}]/search` with `type=link` | Included |
| `reddit_get_post` | `GET /api/info` by `t3_` fullname | Included |
| `reddit_get_posts` | `GET /api/info` by comma-separated `t3_` fullnames | Included |
| `reddit_get_comment` | `GET /api/info` by `t1_` fullname | Included |
| `reddit_get_post_comments` | `GET [/r/{subreddit}]/comments/{article}` | Included |
| `reddit_get_more_comments` | `GET /api/morechildren` | Included, continuation-only |
| `reddit_search_communities` | `GET /subreddits/search` | Included |
| `reddit_get_community` | `GET /r/{subreddit}/about` | Included |
| `reddit_list_community_posts` | `GET /r/{subreddit}/{sort}` | Included |
| `reddit_get_user` | `GET /user/{username}/about` | Included |
| `reddit_list_user_posts` | `GET /user/{username}/submitted` | Included when allowed |
| `reddit_list_user_comments` | `GET /user/{username}/comments` | Included when allowed |

No write, moderation, messaging, chat, voting, saved-content, subscription, award, or private
resource tool is exposed in V1. Public user-history tools must remain capability-gated until
the approved application-only client is verified against those endpoints; a permission
failure must not trigger scraping or user-context escalation.

## 5. Shared Inputs And Safety Controls

Listing tools accept:

- `limit`, default 25 and maximum 100;
- `cursor`, representing at most one subsequent provider page;
- only endpoint-supported sort and time values;
- `include_over_18: bool = false`, which is an additional connector filter and never a
  promise that provider-side safety or age restrictions have been bypassed.

Rules:

- Validate all identifiers, URLs, subreddit names, usernames, enums, query length, and
  cursor binding before an upstream request.
- Accept `reddit.com`, `www.reddit.com`, `old.reddit.com`, and `redd.it` only for explicitly
  supported post/comment forms; reject lookalike domains and redirect URLs.
- Normalize `t3_` posts, `t1_` comments, `t5_` subreddits, and `t2_` users as strings.
- Preserve provider Markdown/plain text exactly. HTML variants are not returned by default.
- Treat deleted, removed, suspended, private, quarantined, and unavailable resources as
  distinct only when the official response safely provides that distinction.
- Do not return moderator-only fields accidentally present in a payload.
- Mark all provider-supplied text as untrusted at the outer result boundary.
- Never auto-drain listings or an entire large comment tree in one MCP call.
- Never describe Reddit search, user listings, or comment traversal as a complete archive.

## 6. Tool Contracts

### `reddit_search_posts`

Inputs:

- `query: str` — required, non-empty after trimming, maximum 512 characters;
- `subreddit: str | null` — exact subreddit name or supported `/r/...` URL;
- `limit: int = 25` — 1-100;
- `cursor: str | null`;
- `sort: relevance | hot | top | new | comments = relevance`;
- `time: hour | day | week | month | year | all = all`;
- `include_over_18: bool = false`.

Behavior:

1. Validate the query and filters before dispatch.
2. Call `/search` globally, or `/r/{subreddit}/search` with `restrict_sr=true`.
3. Force post/link results; never present subreddit or user search rows as posts.
4. Normalize returned posts in provider order and retain their canonical permalinks.
5. Wrap `data.after` in a cursor bound to the query, subreddit, sort, time, limit, access
   mode, and safety setting.
6. Filter provider-returned over-18 rows when the caller did not opt in and emit a warning
   if this makes the returned page shorter.

Reddit search ranking and availability can change. The result is one provider page, not an
exhaustive match set, and `time=all` does not guarantee full historical coverage.

### `reddit_get_post` And `reddit_get_posts`

- Accept a base-36 post ID, `t3_` fullname, canonical post URL, or `redd.it/{id}` URL.
- `reddit_get_posts` accepts at most 100 unique posts and sends their `t3_` fullnames through
  `/api/info` in one request where the provider accepts the resulting URL length.
- Preserve input order and report missing/deleted/unavailable IDs through `missing_ids` and
  warnings when partial success is valid.
- Return a typed `not_found` or `permission_denied` for a missing single post only when the
  official response supports that distinction safely.
- Preserve crosspost references, flair, edit state, and native counters when supplied; do
  not infer vote counts from score or ratios.

### `reddit_get_comment`

- Accept a `t1_` fullname, a base-36 comment ID, or a supported permalink containing both
  post and comment IDs.
- Use `/api/info` for exact lookup and preserve `link_id`/post ID and `parent_id` exactly.
- Return the canonical permalink, body, author reference, creation/edit timestamps, score,
  flair, distinguished/stickied/locked state, and availability fields that are public.
- Do not fetch an entire thread merely to resolve one comment.

### `reddit_get_post_comments`

Inputs:

- `post_ref` — post ID/fullname or supported post/comment URL;
- `limit: int = 100` — bounded by connector policy;
- `sort: confidence | top | new | controversial | old | qa | live = confidence`;
- `depth: int | null` — validated provider-supported positive depth;
- `focus_comment: str | null` — optional comment ID/fullname from the same post;
- `context: int = 0` — 0-8 when a focus comment is supplied;
- `include_over_18: bool = false`.

Behavior:

1. Parse the post and optional comment reference without following arbitrary redirects.
2. Request one official comment-tree response.
3. Normalize the post plus nested comments into a deterministic flat node list and explicit
   parent edges, preserving provider order separately.
4. Convert every `more` object into a safe continuation descriptor. Do not silently omit it
   or claim the branch is complete.
5. Report whether the returned tree is truncated by limit, depth, unavailable comments, or
   unresolved `more` branches.

Comment-tree continuation is not a normal listing `after` token. Because one response can
contain several independent `more` branches, each continuation descriptor has its own opaque
cursor for `reddit_get_more_comments`; the outer `next_cursor` remains `null`.

### `reddit_get_more_comments`

- Accept only an opaque continuation cursor emitted by `reddit_get_post_comments` or a
  previous `reddit_get_more_comments` response.
- The cursor binds the post fullname, up to 100 requested child ID36s, sort, depth, access
  mode, and original safety boundary.
- Call `/api/morechildren` once with `limit_children=true`.
- Normalize returned comments and any newly returned `more` objects using the shared comment
  model and continuation descriptors.
- Serialize calls through a per-client concurrency guard because Reddit documents that only
  one request at a time may be made to this endpoint.
- Never accept raw caller-supplied `children` lists or `link_id`; this prevents the tool from
  becoming an unbounded comment enumerator and keeps continuation provenance intact.

### `reddit_search_communities`

Inputs are `query`, `limit: int = 25`, `cursor`, `sort: relevance | activity = relevance`,
and `include_over_18: bool = false`.

Call `/subreddits/search`, normalize public community metadata, and bind `data.after` to the
complete filter shape. Do not enable user results or treat exact community resolution as
search.

### `reddit_get_community`

- Accept `subreddit`, `r/subreddit`, or a supported Reddit community URL.
- Call `/r/{subreddit}/about` directly; never fall back to search.
- Normalize name/fullname, canonical URL, title, public description, creation time, language,
  subscriber/active counts when returned, over-18/quarantine/restriction state, public type,
  icons/banner, and public submission settings.
- Do not expose moderator lists, traffic, modmail, private settings, or private-community
  details.

### `reddit_list_community_posts`

Inputs:

- `subreddit`;
- `sort: hot | new | top | controversial | rising = hot`;
- `time: hour | day | week | month | year | all = all`, accepted only for `top` and
  `controversial`;
- `limit: int = 25`, `cursor`, and `include_over_18: bool = false`.

Return one listing page and an opaque cursor around `data.after`. A short page does not prove
completion; only the absence of an upstream continuation does. Do not add `best`, home-feed,
personalized, or subscribed-community behavior to the public app-only mode.

### `reddit_get_user`

- Accept `username`, `u/username`, `/user/username`, or supported profile URL.
- Call `/user/{username}/about` exactly; never perform user search as a fallback.
- Normalize public username/fullname, canonical profile URL, creation time, karma components,
  verified/employee/moderator flags, avatar/banner, and suspension/deletion state only when
  returned and safe to expose.
- Do not return premium/gold state in the stable model unless Reddit's current terms and the
  approved use explicitly permit it; avoid fields irrelevant to public research.

### `reddit_list_user_posts` And `reddit_list_user_comments`

- Inputs: `user_ref`, `limit: int = 25`, `cursor`,
  `sort: hot | new | top | controversial = new`, optional `time`, and
  `include_over_18: bool = false`.
- Resolve the username locally from the reference; do not spend a profile lookup first.
- Call only the matching public listing endpoint and return one page.
- Preserve author-deleted and moderator-removed states only as the live API returns them.
- State clearly that listings are current, bounded provider views and not complete user
  histories.
- If application-only access is not approved for these endpoints, omit both tools from
  `tools/list` rather than asking for broader scopes during a request.

## 7. Normalized Result Contract

Every tool returns the shared connector envelope:

```json
{
  "connector": "reddit",
  "tool": "reddit_search_posts",
  "items": [],
  "next_cursor": null,
  "has_more": false,
  "missing_ids": [],
  "warnings": [],
  "provenance": {
    "provider": "reddit_data_api",
    "access_mode": "official_public",
    "observed_at": "2026-08-07T00:00:00Z"
  },
  "usage": {
    "requests": 1,
    "quota": [
      {"bucket": "reddit_data_api_requests", "units": 1}
    ]
  },
  "untrusted_content": true
}
```

Core item models:

- `RedditPost`: fullname/ID36, canonical permalink, title, self-text, outbound URL, author
  reference, subreddit reference, timestamps, flair, content flags, crosspost parent,
  native score/upvote ratio/comment count, media preview metadata, and availability state.
- `RedditComment`: fullname/ID36, canonical permalink, post and parent fullnames, exact body,
  author reference, subreddit reference, timestamps, score, flair, distinguished/stickied/
  locked state, depth where known, and availability state.
- `RedditCommentTreePage`: post reference, flat comment nodes, parent edges, provider order,
  continuation descriptors, selected sort/focus, and explicit completeness reasons.
- `RedditCommunity`: fullname/name, canonical URL, title, public description, creation time,
  language, public type/content flags, subscriber/active counts, and public images/settings.
- `RedditUser`: fullname/username, canonical profile URL, creation time, public karma fields,
  public flags/images, and safely exposed availability state.

IDs remain strings and timestamps normalize to RFC 3339 while retaining the upstream epoch
when useful. Missing counters remain `null`, never zero. Exact Reddit text remains attributed
and is not silently rewritten. Each entity includes a canonical source URL suitable for
citation.

## 8. OAuth, Rate Limits, And Request Strategy

### OAuth lifecycle

- Acquire application-only tokens with HTTP Basic authentication and
  `grant_type=client_credentials`.
- Keep the client secret out of request URLs, logs, cursors, results, and errors.
- Cache tokens in memory and refresh shortly before their reported expiry.
- Coalesce concurrent refresh attempts; on one `401`, invalidate and retry with one newly
  acquired token, then return `credential_invalid`.
- Send bearer-authenticated Data API requests only to the configured OAuth API origin.
- Send the configured descriptive User-Agent on token and Data API requests.

### Rate limits

As of the verification date, Reddit documents 100 queries per minute per OAuth client ID for
eligible free Data API access, averaged over a ten-minute window. Treat that as a dated
planning value, not a hard-coded entitlement.

- Capture `X-Ratelimit-Used`, `X-Ratelimit-Remaining`, and `X-Ratelimit-Reset` after every
  Data API request.
- Use response headers and the deployment's approved agreement as the source of truth.
- When known remaining capacity is exhausted, fail locally with `rate_limited` until reset.
- On `429`, honor `Retry-After` or the reset header; do not wait beyond the request deadline.
- Retry eligible network failures and 5xx responses at most twice with exponential backoff
  and jitter.
- Never retry permanent 4xx responses, deletion/permission outcomes, or invalid credentials
  automatically beyond the single token-refresh rule.
- Never create or rotate OAuth clients to evade rate limits.
- Count OAuth token calls separately as `reddit_oauth_token_requests`; count API operations as
  `reddit_data_api_requests`.

## 9. Internal Architecture

```text
packages/python/opencontext_connectors/
  src/opencontext_connectors/reddit/
    __init__.py
    config.py             # Access approval, OAuth credentials, URLs, HTTP settings
    connector.py          # Tool dispatch and composed operations
    client.py             # Token lifecycle and injected async Data API client
    manifest.py           # Capability-aware MCP tool declarations
    schemas.py            # Stable Reddit result shapes and validated inputs
    normalizers.py        # Reddit listings/things/trees -> stable models
    identifiers.py        # Post, comment, subreddit, user, and URL parsing
    cursors.py            # Versioned listing and comment-continuation cursors
    errors.py             # OAuth/API failures -> connector errors
    rate_limits.py        # Header parsing and local observation state
  tests/reddit/
    fixtures/
    test_client.py
    test_connector.py
    test_contract.py
    test_cursors.py
    test_errors.py
    test_identifiers.py
    test_manifest.py
    test_normalizers.py
    test_rate_limits.py
```

Use an injected `httpx.AsyncClient`. Keep Reddit's `Listing`, `t1`, `t2`, `t3`, `t5`, and
`more` payload shapes inside this package. Provider response types must not leak into the
shared SDK.

The shared usage model may need a provider rate-limit observation type before implementation.
MCP dispatch is already multi-connector aware; Reddit must join the executable manifest and
factory registry without adding provider-specific branches.

## 10. Configuration

Initial environment variables:

```dotenv
REDDIT_ACCESS_MODE=official_public
REDDIT_CLIENT_ID=
REDDIT_CLIENT_SECRET=
REDDIT_USER_AGENT=
REDDIT_API_BASE_URL=https://oauth.reddit.com
REDDIT_TOKEN_URL=https://www.reddit.com/api/v1/access_token
REDDIT_TIMEOUT_SECONDS=10
REDDIT_MAX_RETRIES=2
REDDIT_API_ACCESS_APPROVED=false
REDDIT_ENABLE_USER_HISTORY=false
```

Rules:

- fail readiness when the client ID, client secret, or descriptive User-Agent is missing;
- fail readiness while `REDDIT_API_ACCESS_APPROVED` is false, with instructions to verify
  the intended use against Reddit's current terms/approval rather than merely flipping it;
- enable user-history tools only after a non-destructive capability check with the approved
  application-only client;
- never log credentials, bearer tokens, Basic authorization, complete token responses, raw
  response bodies, or query text by default;
- redact usernames, subreddit names, and post/comment text from operational logs unless a
  separately reviewed debug mode is active;
- use separate approved clients for development and production when Reddit permits it;
- do not add Reddit username/password variables for V1.

## 11. Pagination And Continuations

- Return at most one Reddit listing page per MCP call.
- Listing cursors are versioned and contain tool name, access mode, request fingerprint,
  provider `after` fullname, effective limit, and safety boundary.
- Reject cursors used with a different tool, query, subreddit/user, sort, time filter, limit,
  access mode, or over-18 setting.
- Treat every decoded cursor value as untrusted and revalidate it.
- Never place tokens, secrets, raw content, usernames unrelated to the request, or response
  bodies in cursors.
- Comment continuation cursors additionally bind the post fullname and provider-emitted child
  IDs; callers cannot manufacture arbitrary expansion requests.
- Add authenticated cursor signing when platform secrets land. Until then, validate a request
  fingerprint and all cursor fields defensively.

Provider fullnames used as listing tokens remain opaque to callers. The connector does not
infer completion from page length; only absence of `data.after` sets `has_more=false`.

## 12. Error Model

Map OAuth failures, HTTP responses, API error payloads, and partial rows to stable codes:

| Connector code | Typical condition | Retryable |
| --- | --- | --- |
| `invalid_input` | Invalid ID/URL/name, query, cursor, sort, time, depth, or limit | No |
| `credential_missing` | Missing client ID, secret, or User-Agent | No |
| `credential_invalid` | Rejected/revoked OAuth client or token refresh failure | No |
| `access_not_approved` | Deployment has not confirmed permitted Reddit API use | No |
| `permission_denied` | Private/quarantined resource or insufficient approved access | No |
| `capability_unavailable` | Comment search, user history, or another unsupported operation | No |
| `not_found` | Missing/deleted public resource where safely distinguishable | No |
| `rate_limited` | Client/operation rate limit exhausted | Yes after reset |
| `upstream_unavailable` | Eligible network failure or 5xx | Yes |
| `upstream_schema_changed` | Required listing/thing/tree shape is incompatible | No |

Do not reveal whether a private, banned, quarantined, suspended, or deleted resource exists
unless Reddit's official response safely and explicitly allows that distinction. Provider
status, safe error name, attempt count, and retry timing may appear in redacted structured
details; credentials, token bodies, queries, and User Content never do.

## 13. Compliance And Data Lifecycle

- Use the official OAuth Data API only; no HTML/JSON-page scraping, browser automation,
  undocumented GraphQL, or silent archive-provider fallback.
- Deploy only for an approved use. Commercial or excess-rate research use requires the
  applicable separate Reddit agreement or written approval.
- Preserve User Content and attribution; formatting for display must not change meaning.
- Do not use Reddit User Content for model training without the express permissions required
  by Reddit's terms and the relevant rightsholders.
- Do not infer sensitive attributes, perform surveillance, deanonymize users, or link Reddit
  identities to off-platform identities without explicit consent and policy approval.
- Do not expose bulk archival/export tools or silently crawl all pages/branches.
- Do not return deleted content from caches or retain a historical copy after Reddit removes
  it. De-identification is not a substitute for deletion under Reddit's stated policy.
- V1 stores no Reddit content. Downstream callers are responsible for approved use, retention,
  deletion, security, and user deletion requests.
- A future cache must support revalidation and immediate purge, use a maximum default TTL of
  48 hours or a stricter approved limit, and delete author-identifying fields when a Reddit
  account is deleted.
- If API access or the applicable agreement terminates, stop calls and delete all stored or
  derived Reddit materials as required by the current terms.

## 14. Testing Strategy

### Unit tests

- Parse supported post/comment/community/user references and reject ambiguous paths,
  unsupported shortlinks, lookalike domains, fragments, and mixed thing types.
- Validate query length, names, enums, sort/time compatibility, limits, depth/context, safety
  flags, and cursor binding.
- Normalize complete, sparse, crossposted, edited, over-18, deleted, removed, locked,
  quarantined, suspended, and partial fixtures.
- Preserve base-36/fullname IDs and large counters without numeric conversion loss.
- Flatten nested comment trees into deterministic nodes/edges and preserve `more` branches.
- Reject forged or mismatched listing/comment continuation cursors.
- Parse complete, missing, fractional, and malformed rate-limit headers.

### Mocked upstream tests

- Assert token endpoint Basic auth, form body, descriptive User-Agent, bearer auth, endpoint,
  query parameters, timeouts, redaction, and token reuse/refresh behavior.
- Assert batching and input-order preservation for post lookup.
- Cover missing IDs, empty successful listings, deleted content, private/quarantined content,
  filtered over-18 rows, `401` refresh, `403`, `404`, `429`, retryable 5xx, timeout, invalid
  JSON, and changed payload shapes.
- Verify post searches force link results and subreddit searches do not return users.
- Verify comment-tree results preserve nested parents and every unresolved `more` branch.
- Verify `/api/morechildren` requests are continuation-only, limited to 100 IDs, and
  serialized per client.
- Use sanitized fixtures; CI never needs live Reddit credentials.

### Contract and integration tests

- Every manifest JSON schema matches runtime validation.
- `reddit_search_comments` is absent and returns `capability_unavailable` if called directly.
- User-history tools appear only when the verified capability flag is enabled.
- Every result serializes to the shared envelope with provenance, request usage, rate-limit
  observations, canonical citations, and `untrusted_content=true`.
- Generic MCP `tools/list` and `tools/call` expose and route Reddit tools through an injected
  connector factory.
- Readiness reports missing credentials, placeholder User-Agent, and unacknowledged access
  without leaking configuration values.

### Optional live smoke tests

- Opt in with `REDDIT_LIVE_TESTS=1` only after API approval is documented for the test use.
- Use a dedicated approved development client and small, stable Reddit-owned public resources.
- Acquire one application-only token, execute a minimal fixed request set, and stop well below
  the observed rate limit.
- Run manually or in a protected scheduled job, never on every pull request.
- Record the verification date, endpoints, statuses, rate-limit headers, and enabled
  capabilities; do not record returned User Content or credentials.

## 15. Implementation Sequence And Commit Boundaries

1. **`feat(sdk): add provider rate-limit observations`**  
   Stable rate-limit metadata in connector usage results, if not already available.

2. **`feat(reddit): add oauth client config and readiness`**  
   Approved-use config, token lifecycle, descriptive User-Agent, transport, redaction,
   retries, rate-limit parsing, errors, and mocked tests.

3. **`feat(reddit): add post search and lookup tools`**  
   Replace placeholder schemas, add post identifiers/normalization, search, batch lookup,
   listing cursors, partial results, and tests.

4. **`feat(reddit): add comment lookup and tree tools`**  
   Exact comment lookup, tree normalization, parent edges, `more` continuations, serialized
   expansion, and tests.

5. **`feat(reddit): add community tools`**  
   Community search/exact lookup, sorted post listings, safety filtering, cursors, and tests.

6. **`feat(reddit): add public user tools`**  
   Exact user lookup, capability-gated public post/comment listings, and tests.

7. **`feat(mcp): expose executable reddit connector`**  
   Add the factory/readiness integration to generic dispatch and cover every Reddit tool over
   the MCP transport.

8. **`docs(reddit): add setup compliance and implementation brief`**  
   Add `docs/connectors/reddit/README.md` and the code-adjacent `reddit/IMPLEMENTATION.md`
   after behavior is implemented and verified.

Run repository checks after each applicable commit and keep the implementation brief aligned
with what actually shipped rather than copying the plan unchanged.

## 16. Release Gates

### Gate A — access and safe post vertical slice

- Intended use and OAuth client access are approved before a live request.
- Token acquisition, reuse, refresh, User-Agent, redaction, and rate-limit parsing work.
- Post search and lookup return normalized, citable results through the connector interface.
- Mocked tests cover credentials, pagination, partial results, errors, and retries.

### Gate B — public connector complete

- Comment lookup/tree expansion and community tools pass contract tests.
- User-history tools are either verified and capability-gated or remain absent.
- The connector never advertises comment search.
- Generic MCP listing, dispatch, readiness, and error responses pass integration tests.
- The approved development client passes the opt-in minimal smoke test.

### Gate C — platform controls

- Tenant credentials, persistent rate-limit state, usage ledger, caching, audit trails,
  deletion requests, and revalidation jobs land without changing public result shapes.
- Cached content and author identifiers can be purged promptly when Reddit removes content or
  an account.

### Gate D — broader approved access

- Commercial/research terms and provider approval are documented for the deployment.
- User-context or moderator modes ship only after scopes, consent, encrypted tokens,
  revocation, authorization boundaries, and security review are complete.

## 17. Definition Of Done

The Reddit public connector is done when a clean deployment with one approved confidential
OAuth client and descriptive User-Agent can expose every enabled read-only tool through the
generic MCP registry, execute the full suite against mocked Reddit responses in CI, pass a
minimal opt-in live smoke test for the approved use, return normalized and citable results
with opaque continuations and rate-limit metadata, and safely handle partial, deleted,
removed, private, quarantined, rate-limited, and upstream-failure states without leaking
credentials, advertising comment search, or claiming archival completeness.

## 18. Upstream References

- [Reddit Data API Wiki](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki)
- [Reddit Data API Terms](https://redditinc.com/policies/data-api-terms)
- [Reddit Developer Terms](https://redditinc.com/policies/developer-terms)
- [OAuth Data API reference](https://www.reddit.com/dev/api/oauth)
- [OAuth 2.0 application-only flow](https://github.com/reddit-archive/reddit/wiki/OAuth2#application-only-oauth)
- [Post search endpoint](https://www.reddit.com/dev/api/oauth#GET_search)
- [Exact thing lookup](https://www.reddit.com/dev/api/oauth#GET_api_info)
- [Post comment tree](https://www.reddit.com/dev/api/oauth#GET_comments_{article})
- [Additional comment children](https://www.reddit.com/dev/api/oauth#GET_api_morechildren)
- [Subreddit lookup](https://www.reddit.com/dev/api/oauth#GET_r_{subreddit}_about)
- [Subreddit search](https://www.reddit.com/dev/api/oauth#GET_subreddits_search)
- [User lookup](https://www.reddit.com/dev/api/oauth#GET_user_{username}_about)
- [User history listings](https://www.reddit.com/dev/api/oauth#GET_user_{username}_{where})
