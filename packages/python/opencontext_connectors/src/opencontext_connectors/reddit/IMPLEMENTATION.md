# Reddit Connector Implementation Brief

## Implemented

The Reddit connector is a read-only official Data API adapter with:

- application-only OAuth `client_credentials` authentication;
- in-memory token reuse, single-flight refresh, and one refresh after an unauthorized
  response;
- mandatory approved-access acknowledgement and descriptive User-Agent validation;
- async HTTP with dependency injection, timeouts, bounded retries, rate-limit handling, and
  typed safe errors;
- strict Reddit post, comment, subreddit, user, fullname, and supported URL parsing;
- versioned request-bound listing cursors and branch-specific comment continuation cursors;
- normalization for posts, comments, comment trees, communities, and public users;
- canonical Reddit source URLs, deletion/removal states, partial-result reporting, over-18
  filtering, provenance, request usage, and structured rate-limit observations;
- generic MCP `tools/list`, `tools/call`, and readiness integration;
- mocked connector and API tests that require no live Reddit credentials.

## Tool Surface

Public tools:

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

Capability-gated with `REDDIT_ENABLE_USER_HISTORY=true`:

- `reddit_list_user_posts`
- `reddit_list_user_comments`

`reddit_search_comments` is explicitly rejected with `capability_unavailable`. The official
documented API has post search but no public comment-search endpoint.

## Key Additions

- `config.py`: environment settings, supported access modes, credentials, approval, and
  readiness validation.
- `client.py`: OAuth lifecycle, bearer requests, retries, redaction-safe failures, local
  rate-limit guard, and serialized `/api/morechildren` calls.
- `connector.py`: validation, dispatch, composition, pagination, safety filtering, and result
  envelopes.
- `manifest.py`: JSON schemas and capability-aware MCP declarations.
- `schemas.py`: stable typed post, comment, tree, community, user, and continuation shapes.
- `identifiers.py`: supported IDs, fullnames, and Reddit URL forms.
- `cursors.py`: listing and comment continuation encoding/validation.
- `normalizers.py`: stable post, comment, tree, community, and user results.
- `errors.py`: provider HTTP/OAuth failures mapped to stable connector codes.
- `rate_limits.py` and `quota.py`: header observations and request usage buckets.
- Shared SDK `RateLimitObservation` support.

## Required Credentials And Settings

```dotenv
REDDIT_ACCESS_MODE=official_public
REDDIT_CLIENT_ID=
REDDIT_CLIENT_SECRET=
REDDIT_USER_AGENT=linux:opencontext:0.1.0 (by /u/operator)
REDDIT_API_BASE_URL=https://oauth.reddit.com
REDDIT_TOKEN_URL=https://www.reddit.com/api/v1/access_token
REDDIT_TIMEOUT_SECONDS=10
REDDIT_MAX_RETRIES=2
REDDIT_API_ACCESS_APPROVED=true
REDDIT_ENABLE_USER_HISTORY=false
```

The client ID and secret must belong to a confidential Reddit OAuth application approved for
the intended use. `REDDIT_API_ACCESS_APPROVED=true` is an operator acknowledgement, not a way
to obtain or bypass Reddit approval. Commercial or excess-rate research deployments may need
a separate Reddit agreement.

No Reddit username/password, end-user OAuth token, moderator credential, or third-party
archive key is used.

## Important Behavior

- OAuth tokens are sent only to the configured OAuth API origin; client credentials are sent
  only to the token endpoint.
- Listing calls return one provider page. Search and user listings are not represented as
  complete historical archives.
- Comment `more` branches are returned individually and can be expanded only using the
  provider-issued opaque cursor.
- User-history tools are absent unless explicitly enabled after access verification.
- Over-18 resources are filtered by default without bypassing provider restrictions.
- Deleted/removed content is never reconstructed and the connector has no persistent cache.
- All Reddit text is marked as untrusted and retains canonical attribution.

## Deferred

- End-user authorization-code OAuth and refresh-token storage.
- Private, saved, voted, subscribed, moderator, chat, or messaging data.
- Posting, commenting, voting, saving, moderation, and other write actions.
- Shared caching, persistent rate-limit state, usage ledger, and deletion/revalidation jobs.
- Commercial/research access beyond the deployment's approved agreement.
- Authenticated cursor signing, which depends on platform secret management.

## Verification

Implemented tests cover:

- identifier and URL validation;
- listing and comment cursor round trips/mismatch rejection;
- manifest capability gating and absence of comment search;
- OAuth Basic auth, bearer auth, User-Agent, token reuse, normalization, pagination, request
  usage, and rate-limit observations;
- batch ordering, missing IDs, and over-18 filtering;
- comment-tree flattening, `more` branch creation, and continuation expansion;
- MCP discovery, dispatch, and safe missing-credential errors.

No live Reddit smoke test was run because approved Reddit credentials were not available.
