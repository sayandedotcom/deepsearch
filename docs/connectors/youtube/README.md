# YouTube connector

The YouTube connector is read-only and uses the official YouTube Data API v3. It
supports video/channel search and detail, uploads traversal, comment threads, and
direct comment replies. Public transcript scraping is intentionally unsupported.

## Setup

1. Create or select a Google Cloud project.
2. Enable **YouTube Data API v3** for that project.
3. Create an API key under **APIs & Services → Credentials**.
4. Restrict the key to YouTube Data API v3 and, for a deployed server, restrict its
   application access to the deployment's egress IP addresses.
5. Copy `.env.example` to `.env` and set `YOUTUBE_API_KEY`.

Use separate restricted keys/projects for development, testing, and production. API
keys are attached only inside the HTTP client and must not be placed in tool arguments,
logs, cursors, or error responses.

## Configuration

```dotenv
YOUTUBE_ACCESS_MODE=official_public
YOUTUBE_API_KEY=your-restricted-server-key
YOUTUBE_API_BASE_URL=https://www.googleapis.com/youtube/v3
YOUTUBE_TIMEOUT_SECONDS=10
YOUTUBE_MAX_RETRIES=2
```

`official_public` is the implemented access mode. Owner-authorized and licensed
transcript adapters remain capability-gated and are not advertised.

## Behavior and limits

- Search and detail batches return at most 50 entities; comments return at most 100.
- Each call consumes at most one upstream page and returns an opaque continuation
  cursor when another page exists.
- Search usage is reported in `search_queries`; other read operations are reported in
  `general`.
- Provider text is returned as untrusted content. Missing/hidden counters remain
  `null`, and every entity includes a canonical YouTube URL where possible.
- Private, deleted, or otherwise unavailable enrichment rows appear in `missing_ids`.

The test suite uses mocked HTTP responses and never requires a live key. Live checks
should use a dedicated restricted test key and a very small fixed request set.
