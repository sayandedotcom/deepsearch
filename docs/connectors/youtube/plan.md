# YouTube Connector Implementation Plan

**Status:** Planned  
**Target:** Phase 1 connector proof  
**Last verified against upstream documentation:** 2026-08-07

## 1. Outcome

Deliver a read-only YouTube connector that an MCP client can use to:

- search public videos and channels;
- retrieve one or many videos with public metadata and native engagement statistics;
- resolve channels by ID, handle, or canonical URL;
- traverse a channel's uploads without spending a search request on every page;
- retrieve public comment threads and all available replies;
- return canonical YouTube links, provenance, pagination, warnings, and upstream quota usage;
- expose transcripts only when an owner-authorized or separately licensed provider supports them.

The first production path uses the official YouTube Data API v3. It must not scrape
YouTube pages, promise arbitrary public transcripts, calculate replacement YouTube
metrics, or persist a bulk mirror of YouTube data.

## 2. Delivery boundary

### Included in the connector phase

- One development/server YouTube Data API key loaded from the environment.
- Async official-API client with timeouts, bounded retries, dependency injection, and typed errors.
- Connector tool schemas, input validation, normalization, and opaque pagination cursors.
- Search/detail batching and uploads-playlist traversal.
- Unit, mocked upstream, contract, API, and MCP integration tests.
- Structured quota-consumption metadata on every response.
- Documentation for obtaining and restricting a Google API key.

### Deferred until platform-controls phase

- OpenContext user/workspace authentication.
- Per-tenant credential storage and BYOK selection.
- Enforced user/workspace quotas and usage ledger persistence.
- Shared Redis/database caching.
- Billing and managed provider credits.

The connector still reports upstream requests and quota buckets from day one so the
later ledger can consume a stable interface. No shared cache is implemented now;
response models include `observed_at` and upstream `etag` fields so caching can be
added without changing tool outputs.

## 3. Access modes

| Mode | Credential | Capabilities | Release |
| --- | --- | --- | --- |
| `official_public` | Google API key | Public search, videos, channels, uploads, comments | V1 |
| `official_owner` | Google OAuth 2.0 | Owner-authorized caption tracks and future owner data | After public connector is stable |
| `licensed_provider` | Provider-specific credential | Only capabilities explicitly allowed by contract | Separate adapter and review |

Provider authentication is distinct from OpenContext authentication. V1 needs an API
key to call Google, but it does not need user accounts or tenant credential storage.

## 4. V1 MCP tool catalog

Use narrow tools rather than one overloaded `youtube_search` tool. Narrow names are
easier for agents to select and allow capability gating.

| Tool | Official API calls | Notes |
| --- | --- | --- |
| `youtube_search_videos` | `search.list`, then batched `videos.list` | Returns enriched videos, not thin search snippets |
| `youtube_search_channels` | `search.list`, then batched `channels.list` | Explicit search; channel resolution never silently spends a search call |
| `youtube_get_video` | `videos.list` | Accepts a video ID or supported YouTube URL |
| `youtube_get_videos` | `videos.list` | Up to 50 unique IDs per call; preserves request order and reports missing IDs |
| `youtube_get_channel` | `channels.list` | Accepts channel ID, `@handle`, or supported channel URL |
| `youtube_list_channel_videos` | `channels.list`, `playlistItems.list`, optional `videos.list` | Uses the uploads playlist and supports an enrichment toggle |
| `youtube_get_comments` | `commentThreads.list` | Top-level comments plus the replies embedded by YouTube |
| `youtube_get_comment_replies` | `comments.list` | Fetches remaining replies for one top-level comment |
| `youtube_get_transcript` | `captions.list` and `captions.download`, or licensed provider | Registered only when a transcript-capable mode is configured |

Playlist search/detail and most-popular charts are useful extensions, but they are P1
after the above contract is stable.

## 5. Tool contracts

### `youtube_search_videos`

Inputs:

- `query: str` — required and non-empty after trimming.
- `limit: int = 10` — 1–50 for one tool call.
- `cursor: str | null` — opaque continuation cursor.
- `order: relevance | date | rating | title | viewCount = relevance`.
- `channel_id: str | null`.
- `published_after`, `published_before: RFC3339 | null`.
- `duration: any | short | medium | long = any`.
- `caption: any | closedCaption | none = any`.
- `event_type: any | completed | live | upcoming = any`.
- `region_code: ISO-3166-1 alpha-2 | null`.
- `relevance_language: language code | null`.
- `safe_search: none | moderate | strict = moderate`.

Behavior:

1. Validate parameter combinations before contacting Google.
2. Call `search.list(part=snippet,type=video,maxResults=limit)`.
3. Batch all returned IDs into one `videos.list` call using the standard public parts.
4. Preserve search rank, omit unavailable/private/deleted detail rows, and report their
   IDs in `missing_ids` rather than failing the complete request.
5. Return the upstream next-page token inside an opaque cursor bound to the original
   filters.

### `youtube_search_channels`

Inputs mirror video search where supported: `query`, `limit`, `cursor`, `order`,
`region_code`, `relevance_language`, and `safe_search`.

The service calls `search.list(type=channel)` and enriches results with one batched
`channels.list` request. This tool is for discovery. `youtube_get_channel` is for exact
resolution and must not fall back to search.

### `youtube_get_video` and `youtube_get_videos`

- Accept IDs and common URLs such as `youtube.com/watch?v=...`, `youtu.be/...`,
  `youtube.com/shorts/...`, `youtube.com/live/...`, and embed URLs.
- Batch input is limited to 50 unique IDs, the upstream maximum for ID lists.
- Request `snippet,contentDetails,statistics,status,liveStreamingDetails,topicDetails`.
- Use optional fields for counters that are hidden or unavailable.
- Parse ISO 8601 duration into both the original value and integer seconds.

### `youtube_get_channel`

- Input: `channel_ref`, plus optional localization language.
- Resolve `UC...` IDs with `id`, handles with `forHandle`, and legacy `/user/...` URLs
  with `forUsername`.
- Do not treat arbitrary `/c/...` custom URLs as exact IDs. Return a validation error
  directing callers to `youtube_search_channels` if exact resolution is impossible.
- Request `snippet,contentDetails,statistics,status,brandingSettings,topicDetails`.
- Preserve `hiddenSubscriberCount`; never convert a hidden count into zero.

### `youtube_list_channel_videos`

Inputs:

- `channel_ref` on the first page, or `cursor` on later pages.
- `limit: int = 20`, maximum 50.
- `include_details: bool = true`.

Flow:

1. Resolve the channel and read `contentDetails.relatedPlaylists.uploads`.
2. Page through `playlistItems.list(part=snippet,contentDetails)`.
3. If `include_details`, enrich video IDs with one `videos.list` request.
4. Encode the uploads playlist ID, upstream page token, page size, and enrichment flag
   into the continuation cursor so later pages do not repeat `channels.list`.

### `youtube_get_comments`

Inputs:

- exactly one of `video_id` or `channel_id`;
- `limit: int = 20`, maximum 100;
- `cursor`;
- `order: time | relevance = relevance`;
- optional `search_terms`.

Always request `textFormat=plainText` and `part=snippet,replies`. Each thread reports
`total_reply_count`, returned replies, and `has_more_replies`. A `commentsDisabled`
response becomes a typed, non-retryable capability error instead of an internal error.

### `youtube_get_comment_replies`

Inputs are `parent_comment_id`, `limit` up to 100, and `cursor`. The tool calls
`comments.list(parentId=...,textFormat=plainText)` and returns only direct replies.

### `youtube_get_transcript`

This tool is absent in `official_public` mode. In `official_owner` mode it:

1. requires a valid user OAuth token with the minimum permitted YouTube scope;
2. lists caption tracks for the requested video;
3. selects an explicit language/track or returns available tracks for disambiguation;
4. downloads an authorized track and normalizes supported caption formats into timed
   segments;
5. labels original versus machine-translated text and the access mode.

The official API does not provide arbitrary public transcript text. Licensed-provider
support must be implemented as a separate client behind the same transcript result
contract and enabled only after a policy/contract review.

## 6. Normalized result contract

Every tool returns the same outer envelope:

```json
{
  "connector": "youtube",
  "tool": "youtube_search_videos",
  "items": [],
  "next_cursor": null,
  "has_more": false,
  "missing_ids": [],
  "warnings": [],
  "provenance": {
    "provider": "youtube_data_api_v3",
    "access_mode": "official_public",
    "observed_at": "2026-08-07T00:00:00Z"
  },
  "usage": {
    "requests": 2,
    "quota": [
      {"bucket": "search_queries", "units": 1},
      {"bucket": "general", "units": 1}
    ]
  }
}
```

Core item models:

- `YouTubeVideo`: ID, canonical URL, title, description, channel reference, publish
  time, thumbnails, tags, category, duration, definition, caption flag, licensed
  content, privacy/embeddable status, live state/details, topics, native counters, and
  upstream ETag.
- `YouTubeChannel`: ID, canonical URL, handle/custom URL where available, title,
  description, publish time, country, thumbnails/banner, uploads playlist ID, public
  video/view/subscriber counts, hidden-subscriber flag, topics, and ETag.
- `YouTubeCommentThread`: thread ID, video/channel reference, top-level comment,
  returned replies, total reply count, and continuation status.
- `YouTubeComment`: ID, parent ID, author channel ID/URL where exposed, text, like
  count, published/updated times, and moderation visibility only when authorized.
- `YouTubeTranscript`: video ID, language, track metadata, access mode, translation
  flag, and ordered `{start_ms, duration_ms, text}` segments.

All provider-supplied text is marked as untrusted content in the envelope. Counts are
integers or `null`; missing and hidden values are never fabricated. Every entity has a
canonical YouTube source URL suitable for citation.

## 7. Internal architecture

```text
packages/python/opencontext_connectors/
  src/opencontext_connectors/youtube/
    __init__.py
    config.py             # Environment-backed provider settings
    connector.py          # Tool dispatch and composed operations
    client.py             # Injected async HTTP client for Data API v3
    manifest.py           # Capability-aware MCP tool declarations
    schemas.py            # Validated tool inputs and YouTube output models
    normalizers.py        # Upstream JSON -> stable models
    identifiers.py        # Video/channel ID and URL parsing
    cursors.py            # Versioned opaque cursor encoding/validation
    errors.py             # YouTube reason -> connector error mapping
    quota.py              # Static operation/bucket accounting metadata
  tests/
    youtube/
      fixtures/           # Sanitized upstream JSON responses
      test_identifiers.py
      test_normalizers.py
      test_cursors.py
      test_client.py
      test_connector.py
      test_manifest.py
      test_contract.py
```

The connector SDK must evolve before the YouTube implementation:

- make connector execution async;
- add `ToolContext`, a validated input schema reference, and an async `execute` method;
- replace free-form parameter lists with JSON-Schema-compatible input schemas;
- add result envelope, provenance, usage, warning, and typed error models;
- support manifest capability predicates so transcript tools are not advertised when
  unavailable.

Use an injected `httpx.AsyncClient`, not a generated Google client. This keeps the
adapter small, makes exact HTTP behavior easy to mock, and avoids leaking provider
types into connector contracts.

## 8. Configuration

Initial environment variables:

```dotenv
YOUTUBE_ACCESS_MODE=official_public
YOUTUBE_API_KEY=
YOUTUBE_API_BASE_URL=https://www.googleapis.com/youtube/v3
YOUTUBE_TIMEOUT_SECONDS=10
YOUTUBE_MAX_RETRIES=2
```

Rules:

- fail startup readiness for an enabled YouTube connector with no required key;
- never log API keys, OAuth tokens, complete upstream URLs containing keys, or caption
  bodies;
- recommend API-key restrictions to the YouTube Data API and the deployment's server
  IPs in setup documentation;
- use separate Google projects/keys for development, testing, and production.

OAuth client configuration and encrypted refresh-token storage land with the
`official_owner` mode, after the public connector is stable.

## 9. Pagination and limits

- Never auto-drain every upstream page inside one MCP call.
- Default to 10 search results, 20 uploads/comments, and at most one upstream page.
- Expose `has_more` and one opaque cursor.
- Cursor payloads are versioned and include the tool name, request fingerprint,
  provider page token, and reusable resolved identifiers.
- Reject a cursor used with different filters or a different tool.
- Add cursor signing when platform secrets/authentication land; until then treat
  decoded cursor contents as untrusted and revalidate every field.

## 10. Quota and request strategy

As of the verification date, a default YouTube project receives a separate allowance
of 100 `search.list` calls per day, 100 `videos.insert` calls, and 10,000 daily units
shared by other endpoints. This connector is read-only and never calls `videos.insert`.

Each call records one or more bucket entries rather than one undifferentiated number:

- `search.list`: 1 unit from the `search_queries` bucket;
- `videos.list`, `channels.list`, `playlistItems.list`, `commentThreads.list`, and
  `comments.list`: 1 unit from the general bucket per request;
- caption operations: use their current documented operation costs and keep them in
  the operation registry so upstream changes do not alter business logic.

Optimization rules:

- batch up to 50 video/channel IDs per detail request;
- preserve uploads-playlist context in cursors;
- never retry permanent 4xx failures or quota exhaustion;
- retry connect/read timeouts, 429, and eligible 5xx responses at most twice with
  exponential backoff and jitter;
- honor `Retry-After` when present;
- place search behind the same usage-event interface from V1 even though quota
  enforcement and persistence arrive later.

## 11. Error model

Map provider responses to stable codes:

| Connector code | Typical upstream condition | Retryable |
| --- | --- | --- |
| `invalid_input` | Invalid ID, cursor, filter combination, or date | No |
| `credential_missing` | No API key for enabled mode | No |
| `credential_invalid` | Invalid key or OAuth token | No |
| `permission_denied` | Private resource or insufficient owner scope | No |
| `not_found` | Missing/deleted video, channel, or comment | No |
| `comments_disabled` | Video has comments disabled | No |
| `quota_exhausted` | Search bucket or daily general quota exhausted | No, until reset |
| `rate_limited` | Short-term upstream throttling | Yes |
| `upstream_unavailable` | Eligible 5xx or network failure | Yes |
| `upstream_schema_changed` | Required upstream fields have an incompatible shape | No |

Return a safe message to MCP clients and keep provider status, reason, request ID,
attempt count, and retry timing in structured internal details. Secrets and raw caption
content never enter error logs.

## 12. Testing strategy

### Unit tests

- Parse every supported video/channel URL and reject ambiguous or foreign URLs.
- Validate filter combinations, enum values, limits, RFC 3339 dates, and cursor binding.
- Normalize complete, sparse, live, upcoming, deleted, private, made-for-kids, and
  hidden-subscriber fixtures.
- Convert ISO 8601 durations and large counters without float precision loss.
- Map every relevant upstream error reason.

### Mocked upstream tests

- Assert exact endpoint, query parameters, requested parts, key redaction, timeout,
  batching, order preservation, and pagination behavior.
- Cover partial search enrichment, comments disabled, truncated replies, 429 with
  `Retry-After`, retryable 5xx, timeout, invalid JSON, and changed payload shape.
- Use recorded/sanitized fixtures; CI never depends on the live YouTube API.

### Contract and integration tests

- Every manifest input schema matches the runtime validator.
- Every result serializes to the shared connector envelope.
- `tools/list` advertises only configured capabilities.
- `tools/call` exercises each public tool through the MCP transport with a mocked
  YouTube client.
- FastAPI startup/readiness reports missing YouTube configuration clearly.

### Optional live smoke tests

- Opt in with `YOUTUBE_LIVE_TESTS=1` and a restricted test key.
- Use a small fixed set of public Google-owned resources.
- Run manually or on a scheduled protected job, never on every pull request.
- Consume at most one search request and a few general units per run.

## 13. Implementation sequence and commit boundaries

1. **`feat(sdk): add executable connector contracts`**  
   Async execution, schemas, envelopes, provenance, usage, capabilities, and errors.

2. **`feat(youtube): add typed api client and provider config`**  
   HTTP transport, credentials, retries, redaction, upstream errors, and fixtures.

3. **`feat(youtube): add video search and detail tools`**  
   Identifier parsing, video models, batching, normalization, pagination, and tests.

4. **`feat(youtube): add channel discovery and uploads tools`**  
   Channel resolution/search, uploads traversal, enrichment, cursors, and tests.

5. **`feat(youtube): add comment tools`**  
   Threads, reply pagination, disabled-comment handling, and tests.

6. **`feat(mcp): expose youtube connector tools`**  
   Streamable HTTP MCP registration, capability filtering, and integration tests.

7. **`docs(youtube): add setup compliance and smoke-test guides`**  
   Google project/key setup, restrictions, supported behavior, and limitations.

8. **`feat(youtube): add authorized transcript adapter`**  
   Only after public tools pass their release gate and OAuth/token storage is designed.

After each commit, run `uv run ruff check .`, `uv run pytest`, `pnpm lint`,
`pnpm test`, and `pnpm build` as applicable.

## 14. Release gates

### Gate A — video vertical slice

- Search and detail tools work through the connector interface.
- Search results contain full public statistics and canonical citations.
- Mocked tests cover pagination, partial enrichment, errors, and quota metadata.

### Gate B — public connector complete

- Channel resolution/search, uploads, comments, and replies pass contract tests.
- MCP `tools/list` and `tools/call` work over Streamable HTTP.
- No user auth, ledger, or cache is required to run the local proof.
- A restricted real API key passes the opt-in smoke test.

### Gate C — platform controls

- Add OpenContext authentication, tenant credentials, quota enforcement, usage ledger,
  and shared caching without changing the public tool result contracts.
- Enforce the YouTube data refresh/deletion policy, including the maximum 30-day
  storage period for non-authorized data.

### Gate D — transcripts

- Owner OAuth scopes and token lifecycle pass security review.
- Transcript availability is capability-gated and accurately described.
- Licensed-provider mode ships only with documented contractual permission.

## 15. Definition of done

The YouTube public connector is done when a clean local deployment with one restricted
Google API key can expose the eight public tools over MCP, execute every tool against a
mocked upstream service in CI, pass an opt-in live smoke test, return normalized and
citable results with continuation cursors and quota metadata, and handle all documented
failure modes without leaking credentials or claiming unsupported transcript access.

## 16. Upstream references

- [YouTube Data API reference](https://developers.google.com/youtube/v3/docs)
- [Search: list](https://developers.google.com/youtube/v3/docs/search/list)
- [Videos: list](https://developers.google.com/youtube/v3/docs/videos/list)
- [Channels: list](https://developers.google.com/youtube/v3/docs/channels/list)
- [PlaylistItems: list](https://developers.google.com/youtube/v3/docs/playlistItems/list)
- [CommentThreads: list](https://developers.google.com/youtube/v3/docs/commentThreads/list)
- [Comments: list](https://developers.google.com/youtube/v3/docs/comments/list)
- [Captions: download](https://developers.google.com/youtube/v3/docs/captions/download)
- [Quota and compliance audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits)
- [Developer Policies](https://developers.google.com/youtube/terms/developer-policies)
