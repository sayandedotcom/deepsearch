# YouTube Connector Implementation Brief

**Status:** Implemented  
**Access mode:** `official_public`  
**Provider:** YouTube Data API v3  
**Last updated:** 2026-08-07

## What Was Implemented

The YouTube connector is a read-only public-data connector backed by the official
YouTube Data API v3. It exposes a typed connector implementation, MCP tool manifest,
provider client, normalization layer, cursor handling, quota reporting, API readiness
checks, and mocked tests.

Implemented tools:

- `youtube_search_videos`
- `youtube_search_channels`
- `youtube_get_video`
- `youtube_get_videos`
- `youtube_get_channel`
- `youtube_list_channel_videos`
- `youtube_get_comments`
- `youtube_get_comment_replies`

Transcript support is intentionally not exposed in public API-key mode. The official
API does not provide arbitrary public transcript text; transcript tools should only be
added later behind owner-authorized OAuth or a licensed provider adapter.

## Key Additions

- Async YouTube Data API client with injected `httpx.AsyncClient`, timeouts, bounded
  retries, `Retry-After` handling, JSON validation, and safe provider error mapping.
- Environment-backed connector config in `youtube/config.py`.
- Public tool dispatch and composed operations in `youtube/connector.py`.
- Full MCP tool manifest with JSON input schemas in `youtube/manifest.py`.
- Strict video/channel ID and URL parsing in `youtube/identifiers.py`.
- Versioned opaque pagination cursors bound to the tool and request fingerprint in
  `youtube/cursors.py`.
- Stable result normalization for videos, channels, comments, comment threads, and
  transcript-shaped future outputs in `youtube/normalizers.py` and `youtube/schemas.py`.
- Static quota accounting that reports search operations separately from general
  read operations in `youtube/quota.py`.
- Shared connector SDK execution result models, usage metadata, warnings, provenance,
  and typed execution errors.
- Minimal stateless MCP endpoint support for `initialize`, `ping`, `tools/list`, and
  `tools/call`.
- API readiness behavior that reports a typed missing-credential failure when the
  YouTube API key is not configured.
- Unit and integration-style tests using mocked upstream HTTP responses.

## Required Configuration

Set these values in `.env` before using the connector against the real provider:

```dotenv
YOUTUBE_ACCESS_MODE=official_public
YOUTUBE_API_KEY=your-restricted-server-key
YOUTUBE_API_BASE_URL=https://www.googleapis.com/youtube/v3
YOUTUBE_TIMEOUT_SECONDS=10
YOUTUBE_MAX_RETRIES=2
```

`YOUTUBE_API_KEY` is required for runtime use. Tests do not require a live key because
they use mocked HTTP responses.

## API Key Requirements

Create the key in Google Cloud:

1. Enable **YouTube Data API v3** for the Google Cloud project.
2. Create an API key under **APIs & Services -> Credentials**.
3. Restrict the key to **YouTube Data API v3**.
4. For deployed environments, restrict application access to known server egress IPs.
5. Use separate keys/projects for development, testing, and production.

The key must stay server-side. It must not be passed in tool arguments, cursors, logs,
MCP responses, or connector error details.

## Important Runtime Behavior

- Search tools enrich thin search results with batched detail calls.
- `youtube_get_videos` accepts up to 50 unique videos and preserves request order.
- `youtube_list_channel_videos` uses the channel uploads playlist instead of spending
  search calls on each page.
- Comment tools request plain-text provider output and return only public comments.
- Private, deleted, hidden, or unavailable enrichment rows are reported through
  `missing_ids` where partial results are valid.
- Hidden counters remain `null`; the connector does not fabricate public counts.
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

No live provider smoke test was run because no API key was available in the workspace.

