# Product Requirements Document: Open-Source Context Connector Gateway

**Working title:** OpenContext  
**Status:** Draft v0.1  
**Date:** 2026-08-06  
**Owner:** TBD  
**Initial release:** Read-only social research connectors for Reddit, X, YouTube, and LinkedIn-compatible data providers

## 1. Executive summary

OpenContext is an open-source, self-hostable Model Context Protocol (MCP) gateway that gives AI assistants one secure endpoint for searching and retrieving structured context from specialized data sources.

The first release focuses on four high-value social and professional sources:

- Reddit: posts, comments, communities, and public users.
- X: posts, profiles, lists, and conversations.
- YouTube: videos, channels, comments, engagement statistics, and permitted transcripts.
- LinkedIn: authenticated account/page data through official APIs, plus public professional data through separately licensed providers.

Users connect OpenContext once to Codex, ChatGPT, Claude, Cursor, or another MCP client. The host agent remains responsible for reasoning and synthesis. OpenContext authenticates the user, exposes a controlled tool catalog, routes tool calls to the configured provider, normalizes results, enforces budgets and retention policies, and returns structured data with provenance.

The product differentiates on:

- An open-source and self-hostable core.
- Bring-your-own-key (BYOK) as the default.
- A single remote Streamable HTTP MCP endpoint.
- Transparent upstream provider, cost, cache, and provenance metadata.
- Official-API and licensed-provider modes instead of undisclosed scraping.
- Privacy-preserving logging and provider-specific retention enforcement.
- A connector SDK that can wrap REST, OpenAPI, GraphQL, or upstream MCP services.

## 2. Problem

General web search is insufficient for many agent workflows. Search engines often omit or poorly structure:

- Deep comment threads and community context.
- Social conversations and reply graphs.
- Account, channel, and engagement metadata.
- Professional profiles and company relationships.
- Platform-specific filtering and pagination.
- Live metrics, deleted-content state, and API provenance.

Today, users must install many MCP servers, acquire and store multiple credentials, learn incompatible schemas, manage provider quotas, and trust several operators with their prompts and results. Existing hosted aggregators solve installation but are closed, obscure underlying provider costs, may retain tool arguments and results, and do not offer a self-hosted path.

## 3. Product vision

> Give every agent one trustworthy, inspectable gateway to the world's structured public and authorized data.

OpenContext should become the connector layer between an agent and data providers. It is not a chatbot, general-purpose autonomous agent, data broker, or model-training corpus.

## 4. Product principles

1. **One endpoint, explicit providers.** Installation is unified, but every result identifies its source and fulfillment provider.
2. **Official or licensed access first.** The default distribution must not depend on browser automation that violates platform rules.
3. **BYOK first.** Self-hosted users own provider accounts, credentials, quotas, and data paths.
4. **Read-only by default.** V1 contains no social posting, messaging, following, liking, or destructive tools.
5. **No hidden AI.** The gateway does not need an LLM to proxy a deterministic tool call.
6. **Data minimization.** Content is not logged by default and is cached only when the provider permits it.
7. **Costs are part of the schema.** Tools expose estimated and settled upstream cost or quota usage.
8. **Tool supply-chain control.** New or changed tools never become available to a workspace without an explicit version or approval policy.
9. **Untrusted content stays labeled.** Social posts, comments, transcripts, and webpage text are returned as untrusted external content.
10. **Portable connectors.** A connector must work in the hosted service and self-hosted Docker deployment without a rewrite.

## 5. Goals and non-goals

### 5.1 Goals

- Connect an MCP-compatible client in under five minutes.
- Offer useful read-only workflows across all four launch platforms.
- Support both self-hosted and managed deployments.
- Support provider credentials owned by either the workspace or hosted operator.
- Normalize common social entities without discarding provider-specific fields.
- Enforce provider-specific authentication, usage, attribution, retention, and deletion rules.
- Give users per-call spending controls and usage visibility.
- Make adding a conventional read-only connector possible in one engineering day after credentials and API access are available.
- Provide a public connector test suite and compatibility score.

### 5.2 Non-goals for V1

- Training or fine-tuning models on retrieved platform content.
- A persistent cross-platform social-data warehouse.
- Automated posting, direct messages, comments, likes, follows, or list mutation.
- Circumventing API restrictions, paywalls, authentication, rate limits, robots rules, or deleted-content requirements.
- Anonymous access to authenticated or private data.
- Recreating the native Reddit, X, YouTube, or LinkedIn user experience.
- Email or phone-number enrichment.
- An embedded chat model or research-agent orchestration engine.

## 6. Target users

### 6.1 Primary personas

**AI-assisted researcher**

- Wants community opinions, primary-source conversations, creator data, and cited evidence.
- Values broad read access, provenance, filtering, and exportable structured results.

**Founder, product manager, or analyst**

- Wants to find complaints, feature requests, competitors, influencers, and market narratives.
- Needs cost limits, repeatable queries, and clear data freshness.

**Developer building agents**

- Wants one MCP endpoint and predictable tool schemas.
- Needs BYOK, local deployment, test fixtures, and programmatic configuration.

**Security-conscious organization**

- Wants connector allowlists, audit metadata, tenant isolation, retention controls, and no content logging.

### 6.2 Jobs to be done

- “Find recurring complaints about my product across relevant Reddit communities.”
- “Trace how a topic spread across X conversations and identify the accounts driving it.”
- “Find YouTube creators covering a category and compare recent video performance.”
- “Research a company and its publicly licensed professional footprint.”
- “Give my agent these capabilities without separately installing and maintaining four MCP servers.”

## 7. Data-access modes

Every connector instance must declare one of these modes. The mode must be visible in the dashboard, tool descriptions, usage records, and result envelope.

| Mode | Description | Credential owner | Default status |
| --- | --- | --- | --- |
| Official API | Direct call to the platform's supported API | Workspace or hosted operator | Preferred |
| Licensed provider | Call to a data vendor whose agreement permits the requested use | Workspace or hosted operator | Allowed after provider review |
| Upstream MCP | Proxy to an existing provider MCP server | Workspace or hosted operator | Allowed after schema/security review |
| Community adapter | Self-hosted adapter installed by the operator | Operator | Disabled in hosted cloud |
| Browser extraction | Browser automation or scraping | Operator | Not shipped for platforms that prohibit it |

The hosted service must maintain an allowlist of approved connectors. Self-hosted operators may install community adapters, but the UI must not describe them as officially permitted or licensed unless verified.

## 8. V1 scope and release sequence

### 8.1 Foundation release

- Streamable HTTP MCP endpoint at `/mcp`.
- OAuth 2.1 protected-resource metadata and authorization flow.
- Workspaces, users, roles, and tenant isolation.
- Encrypted provider credential storage.
- Connector registry and manifest format.
- Dynamic `tools/list` based on enabled connectors and user policy.
- Tool invocation, timeouts, cancellation, retries, and normalized errors.
- Usage ledger, quota accounting, cost estimates, and spending limits.
- Provider-aware cache and deletion scheduler.
- Audit metadata without request/result content by default.
- Docker Compose self-hosted deployment.
- Web dashboard and generated installation instructions.

### 8.2 Social research release

- Reddit connector.
- X connector.
- YouTube connector.
- LinkedIn Official connector with narrow approved capabilities.
- Pluggable LinkedIn Data Provider connector for licensed public-profile/company search.
- Cross-platform result model and source links.

### 8.3 Catalog expansion release

- Web search and clean-page retrieval.
- Generic upstream-MCP proxy.
- Apify Actor adapter.
- Financial, travel, local-business, podcast, developer, and academic connector families.

## 9. V1 connector requirements

### 9.1 Reddit

#### Customer promise

Search public Reddit posts and communities, retrieve complete available discussion threads, inspect public user activity, and return canonical Reddit URLs with community and engagement context.

#### Access strategy

- Preferred mode: Reddit Data API using a registered OAuth client.
- Commercial hosted usage is gated on Reddit approval or a commercial agreement.
- Licensed-provider mode may add capabilities the official API does not expose, such as global comment keyword search.
- Unauthenticated `.json` endpoints are not a production data source.

Reddit currently requires registered OAuth clients, enforces 100 queries per minute per OAuth client ID for eligible free access, requires a descriptive User-Agent, and requires deleted content to be removed. Reddit recommends routinely removing stored user content within 48 hours. See [Reddit's current Data API guidance](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki).

Reddit also states that Reddit content may not be used for model training without explicit consent. See [Developer Platform & Accessing Reddit Data](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Reddit-Developer-Interfaces).

#### MCP tools

| Tool | Description | Availability |
| --- | --- | --- |
| `reddit_search_posts` | Search posts by query, community, sort, time range, and NSFW policy | Official API |
| `reddit_get_post` | Fetch one post with current score, author state, media, flair, and canonical URL | Official API |
| `reddit_get_comments` | Fetch a paginated comment tree, including available replies | Official API |
| `reddit_list_community_posts` | List hot, new, top, rising, or controversial posts in a community | Official API |
| `reddit_search_communities` | Find communities by name or query | Official API |
| `reddit_get_community` | Retrieve description, rules where available, subscriber count, and moderation metadata | Official API |
| `reddit_get_user` | Retrieve a public user summary and account metadata | Official API |
| `reddit_list_user_activity` | List available public posts and comments for a user | Official API |
| `reddit_search_comments` | Search comments by keyword across configured scope | Licensed-provider only |

#### Required inputs and controls

- All list tools accept `limit` with a server-enforced maximum.
- Pagination uses opaque cursors; raw Reddit `after` tokens may be preserved in `_meta`.
- Search supports `sort`, `time_range`, `community`, `include_nsfw`, and `language` where supported.
- `include_nsfw` defaults to `false` at workspace and call level.
- User lookup accepts username, profile URL, or canonical Reddit user ID.

#### Normalized output

- Post ID, title, body, author, community, timestamps, score, upvote ratio, comment count, flair, media links, permalink, and source URL.
- Comment ID, parent ID, depth, body, author, timestamp, score, distinguished state, edited/deleted state, and permalink.
- Community ID, name, title, description, subscriber count, NSFW flag, and canonical URL.
- Raw provider fields may be included under `provider_data` only when explicitly requested.

#### Compliance requirements

- Store fetched Reddit content for no more than 24 hours by default.
- Revalidate cached objects before serving data older than the configured freshness threshold.
- Maintain a purge queue for deleted posts, comments, and accounts.
- Remove deleted content and author-identifying fields, not merely anonymize them.
- Never use Reddit content for model training or embedding-corpus creation in the hosted product.
- Do not expose a “download subreddit” or bulk archival tool in V1.

#### Acceptance criteria

- A user can search a term, open a result, and retrieve at least two levels of comments with correct source links.
- Pagination produces no duplicate IDs within one tool invocation.
- Rate-limit headers update the usage ledger and trigger backoff before a `429` retry.
- A simulated deletion event purges cached content and author identifiers.
- Provider-only tools do not appear unless an eligible licensed provider is configured.

### 9.2 X

#### Customer promise

Search recent or historical public posts, resolve profiles, inspect timelines and lists, and reconstruct public conversations with explicit upstream cost controls.

#### Access strategy

- Official X API only in the hosted distribution.
- OAuth 2.0 app-only for public data; user-context OAuth only for authorized account-specific data.
- Recent search covers the last seven days; full-archive search requires eligible paid access. See [X Search Posts](https://docs.x.com/x-api/posts/search/introduction).
- Browser automation and scraping are not shipped. X's current [Developer Guidelines](https://docs.x.com/developer-guidelines) prohibit non-API automation and model training on X data.

As of this PRD, X uses pay-per-use pricing. Public documentation lists $0.005 per Post read, $0.010 per User read, and $0.005 per List read, subject to change. Pricing must be date-stamped and configurable rather than hard-coded into business logic. See [X API pricing](https://docs.x.com/x-api/getting-started/pricing).

#### MCP tools

| Tool | Description |
| --- | --- |
| `x_search_recent_posts` | Search public posts from the recent-search window using supported operators |
| `x_search_all_posts` | Search the full archive when the configured account permits it |
| `x_get_post` | Retrieve one post with requested expansions and metrics |
| `x_get_posts` | Retrieve up to the provider-supported batch maximum by ID |
| `x_get_conversation` | Retrieve posts sharing a conversation ID and construct a reply graph |
| `x_get_user` | Resolve and retrieve a public user by ID, username, or URL |
| `x_get_user_posts` | Retrieve a public user's available timeline |
| `x_get_user_mentions` | Retrieve available mentions for an authorized or public user as permitted |
| `x_get_list` | Retrieve metadata for one list |
| `x_get_list_posts` | Retrieve posts from a list timeline |
| `x_get_list_members` | Retrieve list members with explicit result and cost limits |

#### Required inputs and controls

- Search accepts X query syntax, start/end time, expansions, fields, limit, and cursor.
- A query-builder helper validates operators before a billable call.
- Every billable tool accepts `max_cost_usd`; calls are rejected before dispatch if the estimate exceeds it.
- Workspace limits include per-call, daily, and monthly X spending caps.
- The default maximum is 25 returned posts or 10 returned users per call.
- Full-archive search is hidden when unavailable.

#### Normalized output

- Post ID, text, author, timestamps, conversation ID, reply/quote/repost relationships, public metrics, language, entities, media references, edit history, and canonical URL.
- User ID, username, display name, description, verified state where provided, public metrics, profile image, location, and canonical URL.
- List ID, name, description, owner, member/follower counts, privacy state, and canonical URL.

#### Compliance requirements

- Delete or cease displaying removed X content within 24 hours when required.
- Poll or batch-check stored IDs for non-Enterprise deployments; consume compliance streams when eligible. X documents both [batch compliance](https://docs.x.com/x-api/compliance/batch-compliance/introduction) and [Enterprise compliance streams](https://docs.x.com/x-api/compliance/streams/introduction).
- No model training, sensitive-attribute inference, surveillance, or unconsented off-X identity matching.
- Preserve content and attribution; do not silently rewrite post text.
- Never expose raw provider credentials or non-public metrics to an unauthorized user.
- Do not create duplicate developer apps to evade limits.

#### Acceptance criteria

- Recent search returns posts with author expansions and canonical links.
- Conversation retrieval builds correct parent-child relationships for available replies.
- The cost estimator blocks a call above `max_cost_usd` without contacting X.
- A simulated delete/protect compliance event removes affected content within the configured SLA.
- Full-archive and user-context tools appear only when the credential supports them.

### 9.3 YouTube

#### Customer promise

Search videos and channels, inspect public engagement data, list channel uploads, retrieve comments, and obtain transcripts only when the configured access mode permits it.

#### Access strategy

- YouTube Data API v3 with a Google Cloud API key for public reads.
- OAuth 2.0 for user-authorized or owner-only data.
- Licensed-provider mode may offer public transcripts only after a separate policy and contract review.
- The product must not imply that arbitrary public transcripts are available through the official YouTube API. Official caption download requires authorization and permission to edit the video. See [Captions: download](https://developers.google.com/youtube/v3/docs/captions/download).

Under YouTube's granular quota model, projects commonly start with 100 `search.list` calls per day, 100 `videos.insert` calls per day, and 10,000 units per day combined for other endpoints. A `search.list` call costs 1 unit in the Search Queries bucket, while many detail/list calls cost 1 general unit. The connector must use bucket-aware accounting and optimize search-to-detail fan-out. See the [YouTube API overview](https://developers.google.com/youtube/v3/getting-started), [quota and compliance audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits), and [Search: list](https://developers.google.com/youtube/v3/docs/search/list).

#### MCP tools

| Tool | Description | Availability |
| --- | --- | --- |
| `youtube_search` | Search videos, channels, or playlists with supported filters | Official API |
| `youtube_get_video` | Get video metadata, statistics, content details, and topic/category data | Official API |
| `youtube_get_videos` | Batch video-detail lookup | Official API |
| `youtube_get_channel` | Resolve and retrieve a channel with public statistics | Official API |
| `youtube_list_channel_videos` | List videos through the channel's uploads playlist | Official API |
| `youtube_get_comments` | Retrieve top-level comments and available replies | Official API |
| `youtube_get_comment_replies` | Retrieve remaining replies for a top-level comment | Official API |
| `youtube_get_transcript` | Retrieve permitted captions/transcript with timestamps and language | Owner-authorized or licensed-provider mode |

The official API supports video/channel search and comment threads. See the [YouTube Data API reference](https://developers.google.com/youtube/v3/docs) and [CommentThreads: list](https://developers.google.com/youtube/v3/docs/commentThreads/list).

#### Required inputs and controls

- Search accepts query, type, channel, publish dates, duration, caption availability, language, region, order, safe-search mode, limit, and cursor where supported.
- Detail calls request only required `part` fields.
- Search can optionally enrich results with a batched video/channel detail call, with the additional quota estimate shown before execution.
- Transcript calls require explicit `access_mode`, requested language, and optional translation target.
- `safe_search` defaults to `moderate`.

#### Normalized output

- Video ID, title, description, channel, publish time, duration, category, thumbnails, tags when returned, live status, view/like/comment counts, caption availability, and canonical URL.
- Channel ID, title, description, custom URL, country where returned, subscriber visibility/count, total views, public video count, uploads playlist, thumbnails, and canonical URL.
- Comment ID, author channel, text, timestamp, like count, reply count, moderation visibility, and canonical URL.
- Transcript segments contain start time, duration, text, language, source mode, and machine-translation indicator.

#### Compliance requirements

- Cache non-authorized API data for no more than 30 days and refresh or delete it by that point. See [YouTube Developer Policies](https://developers.google.com/youtube/terms/developer-policies).
- Use shorter defaults: 15 minutes for live metrics, 6 hours for video statistics, and 24 hours for metadata.
- Do not calculate or present synthetic YouTube metrics as though they came from YouTube.
- Clearly distinguish cross-platform derived analysis from native YouTube metrics.
- Do not create a bulk video mirror or persistent transcript corpus.
- Preserve YouTube attribution and canonical watch/channel links.
- Honor authenticated-user deletion requests within policy deadlines.

#### Acceptance criteria

- Search followed by batched detail enrichment stays within the displayed quota estimate.
- A channel lookup can list recent uploads without invoking `search.list` for every page.
- Comments pagination retrieves remaining replies without duplicating the embedded replies.
- Transcript tools are absent when neither owner authorization nor an approved provider is configured.
- Cached API data is refreshed or purged before the 30-day maximum.

### 9.4 LinkedIn and professional data

#### Customer promise

Support permitted LinkedIn account/page workflows through official APIs and offer public professional/company research only through a separately licensed data provider whose terms authorize that use.

#### Critical product constraint

LinkedIn's official APIs do not provide an open, generic public-person search API. Open permissions primarily cover Sign in with LinkedIn and posting on behalf of the authenticated member. Most profile, organization, marketing, and sales capabilities require program approval. See [Getting Access to LinkedIn APIs](https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access) and [Increasing Access](https://learn.microsoft.com/en-us/linkedin/marketing/increasing-access?view=li-lms-2026-05).

The official Profile API restricts storage to the authenticated member's own permitted data and says data for other members may not be stored. See [LinkedIn Profile API](https://learn.microsoft.com/en-us/linkedin/shared/integrations/people/profile-api).

LinkedIn Marketing API data has additional restrictions: member data cannot be used for generic sales, recruiting, lead creation, exporting, or combining into profiles; much profile data may be stored for only 24 hours and social activity for 48 hours. See [Restricted Uses of LinkedIn Marketing APIs and Data](https://learn.microsoft.com/en-us/linkedin/marketing/restricted-use-cases?view=li-lms-2026-04).

Therefore OpenContext must ship two visibly separate connectors.

#### Connector A: LinkedIn Official

| Tool | Description | Requirement |
| --- | --- | --- |
| `linkedin_get_me` | Retrieve the authenticated member's permitted basic profile | OpenID Connect/profile permission |
| `linkedin_get_organization` | Retrieve an administered organization's permitted metadata | Approved organization access |
| `linkedin_list_organization_posts` | Retrieve permitted posts for an administered organization | Community Management approval |
| `linkedin_get_post` | Retrieve a permitted organization/member post | Approved scope |
| `linkedin_get_post_comments` | Retrieve permitted comments and reactions for page/profile management | Approved scope |
| `linkedin_get_page_analytics` | Retrieve permitted page/post analytics | Approved analytics scope |

This connector is not marketed as public profile search and must enforce the authorized member/page audience. Legal and platform-policy review is required before exposing any official LinkedIn member data through a remote MCP, because returning it to an external agent or client may constitute export or onward transfer.

#### Connector B: Professional Data Provider

The initial implementation may target a provider such as Crustdata, Fiber, People Data Labs, Apollo, or another vendor, but launch requires a contract review covering agent output, caching, onward transfer, and the intended commercial use.

| Tool | Description |
| --- | --- |
| `professional_search_people` | Search licensed professional records by title, company, location, seniority, skills, or query |
| `professional_get_person` | Enrich one licensed professional record by provider ID or supported URL |
| `professional_search_companies` | Search licensed companies by industry, size, location, growth, or keywords |
| `professional_get_company` | Retrieve one licensed company profile |
| `professional_list_company_posts` | Retrieve licensed company social activity when contractually allowed |
| `professional_search_jobs` | Search licensed job listings by company, title, location, and date |

Provider-branded tool aliases may also be exposed, but the generic names must never claim the underlying data came from LinkedIn's official API.

#### Required inputs and controls

- Every result includes `access_mode = official | licensed_provider`.
- Licensed records include `provider`, `provider_record_id`, `source_urls`, `permitted_uses`, and `retention_expires_at` where applicable.
- Workspace admins can disable person search while allowing company search.
- Bulk limits are conservative by default: 10 people or 25 companies per call.
- Sensitive personal attributes, private contact information, and inferred protected traits are excluded from V1 schemas.

#### Compliance requirements

- Do not scrape LinkedIn in the hosted or official self-hosted distribution.
- Official LinkedIn data must follow its audience, use-case, export, combination, and 24/48-hour storage restrictions.
- A licensed provider must be reviewed before being marked “verified.”
- Never describe third-party data as official LinkedIn data.
- Do not offer email enrichment, mass outreach, recruiting ranking, or sensitive-trait inference in V1.
- Results must retain provider attribution and contractual deletion signals.

#### Acceptance criteria

- `linkedin_get_me` returns only the authenticated member's permitted fields.
- Organization tools reject a user who lacks the required role or scope.
- Public person/company search tools do not appear without a licensed provider.
- Every professional result identifies its actual fulfillment provider.
- Provider retention expiry triggers automatic cache deletion.

## 10. Common MCP tool behavior

### 10.1 Tool naming and discovery

- Native tools use stable snake-case names prefixed by domain, such as `reddit_search_posts`.
- Tools are visible only when the connector is enabled, healthy, authenticated, and permitted for the user.
- Tool schemas are versioned independently from connector implementation versions.
- Changed tool catalogs emit `notifications/tools/list_changed` where supported.
- For catalogs larger than 50 enabled tools, the server also exposes:
  - `catalog_search`
  - `catalog_describe`
  - `catalog_call`
- Direct tools remain available for clients that do not use dynamic discovery well.

### 10.2 Tool annotations

- All V1 retrieval tools declare `readOnlyHint = true`.
- Tools reaching public external services declare `openWorldHint = true` where applicable.
- No V1 tool declares destructive behavior.
- Future write tools require explicit user approval even if the workspace auto-approves read tools.
- Installation helpers may recommend auto-approval only for a pinned list of read-only tools, not blindly for future tools.

### 10.3 Result envelope

Every successful tool result returns structured content in this shape:

```json
{
  "data": [],
  "provenance": {
    "platform": "reddit",
    "provider": "reddit_data_api",
    "access_mode": "official",
    "source_urls": [],
    "retrieved_at": "2026-08-06T00:00:00Z"
  },
  "usage": {
    "upstream_requests": 1,
    "quota_units": null,
    "estimated_cost_usd": 0,
    "settled_cost_usd": 0,
    "cache_hit": false
  },
  "pagination": {
    "next_cursor": null,
    "has_more": false
  },
  "warnings": [],
  "content_trust": "untrusted_external"
}
```

### 10.4 Errors

Errors use stable codes:

- `AUTH_REQUIRED`
- `SCOPE_REQUIRED`
- `CONNECTOR_DISABLED`
- `PROVIDER_UNAVAILABLE`
- `RATE_LIMITED`
- `BUDGET_EXCEEDED`
- `QUOTA_EXCEEDED`
- `NOT_FOUND_OR_DELETED`
- `CONTENT_RESTRICTED`
- `INVALID_QUERY`
- `UNSUPPORTED_ACCESS_MODE`
- `RETENTION_POLICY_BLOCKED`

Errors must include whether a provider request was made, whether money/quota was consumed, a retry recommendation, and a correlation ID. Provider credentials and raw internal errors must never be returned.

## 11. Functional requirements

### 11.1 Accounts and workspaces

- Email/OIDC login.
- Workspace roles: owner, admin, developer, user, auditor.
- Per-workspace connector and tool policies.
- Personal and shared provider credentials.
- User-level OAuth grants where a platform requires delegated access.
- Export and deletion of account/configuration data.

### 11.2 Connector management

- Browse the connector catalog without connecting a provider.
- See supported tools, access mode, required scopes, cost model, data classes, and retention rules.
- Connect through OAuth, API key, upstream MCP URL, or environment-provided secret.
- Test credentials without consuming a billable data call when the provider offers an auth/check endpoint.
- Enable, disable, pin, or upgrade a connector version.
- Restrict individual tools and set approval recommendations.
- Display connector health and latest successful call.

### 11.3 Installation experience

- Generate configurations for Codex, Claude, Cursor, VS Code, and generic MCP clients.
- Provide a remote MCP URL and OAuth flow.
- Generate a concise agent-installation prompt.
- Verify the client through a non-billable `system_connection_status` tool.
- Explain when a new client session or restart is required.
- Never put long-lived bearer tokens directly in generated prompts.

### 11.4 Usage and budgets

- Append-only usage ledger with idempotency keys.
- Reserve estimated cost before dispatch and settle actual cost afterward.
- Refund reservations on validation, gateway, and upstream server failures.
- Show provider units and currency separately; do not hide variable provider costs behind one opaque credit.
- Per-tool, per-provider, daily, and monthly budgets.
- Hard-stop and alert thresholds.
- Usage export in CSV/JSON.

### 11.5 Caching and retention

- Cache policy defined in each connector manifest.
- Cache keys include provider, tenant, normalized arguments, access mode, and authorization boundary.
- No cross-tenant cache sharing unless the provider license expressly permits it.
- Data-class-specific TTLs.
- Scheduled revalidation and deletion jobs.
- Legal hold cannot override platform deletion obligations.
- Self-hosted operators can shorten but not silently lengthen a verified connector's declared maximum retention.

### 11.6 Audit and observability

- Log user, workspace, tool, provider, timing, status, cost, and correlation ID.
- Do not log tool arguments or result content by default.
- Optional content logging requires workspace opt-in, redaction controls, and a retention period.
- OpenTelemetry traces with secrets and content redacted.
- Metrics for call success, latency, provider errors, retries, cache hits, rate limits, budget blocks, and deletion SLA.

## 12. Connector SDK requirements

Every connector is a separately versioned package containing:

- Manifest.
- Authentication adapter.
- Tool definitions and JSON Schemas.
- Provider client.
- Result normalizers.
- Cost/quota estimator.
- Cache and retention policy.
- Error mapper.
- Health check.
- Contract tests and recorded, sanitized fixtures.
- Licence and policy metadata.

Minimum manifest fields:

```yaml
id: x-official
version: 1.0.0
display_name: X
access_modes: [official]
auth: [oauth2_app, oauth2_user]
transport: rest
data_classes: [post, profile, list, conversation]
default_cache_ttl_seconds: 900
maximum_retention_seconds: 86400
content_logging_allowed: false
training_use_allowed: false
tools:
  - x_search_recent_posts
policy_urls: []
```

The SDK must support:

- REST/OpenAPI and GraphQL providers.
- Upstream Streamable HTTP or stdio MCP servers.
- Synchronous calls and queued long-running jobs.
- Cursor pagination and page-number pagination.
- Streaming results where the client supports them.
- Provider-specific raw fields without polluting normalized schemas.
- Deterministic replay from sanitized fixtures.

## 13. Technical architecture

```text
MCP clients
    |
    v
Streamable HTTP MCP gateway
    |
    +-- OAuth/resource server and tenant policy
    +-- Tool registry and schema versioning
    +-- Budget, rate-limit, and approval policy
    +-- Usage ledger and audit metadata
    +-- Cache/retention/deletion service
    |
    v
Connector runtime
    |
    +-- Official REST/GraphQL API
    +-- Licensed data provider
    +-- Upstream MCP server
    +-- Self-hosted community adapter
```

Recommended initial implementation:

- TypeScript and the official MCP TypeScript SDK.
- Hono or Express for the HTTP layer.
- PostgreSQL for tenants, configuration, usage, and deletion state.
- Redis for rate limits, short-lived cache, distributed locks, and job coordination.
- A PostgreSQL-backed or Redis-backed worker queue for revalidation and deletion.
- OIDC/OAuth provider abstraction; a self-hostable provider must be supported.
- Envelope encryption for provider secrets with pluggable KMS.
- OpenTelemetry for metrics and traces.
- Docker Compose for development and small self-hosted deployments.

The gateway should be horizontally stateless. Session state, idempotency, locks, and job state live in shared stores.

## 14. Non-functional requirements

### Performance

- Added gateway latency: p95 under 200 ms excluding provider time.
- `tools/list`: p95 under 500 ms with a warm registry.
- Connector status: p95 under 300 ms without a provider network call.
- First result should stream or return within the provider's practical latency window.
- Enforce result-size and token-size limits before returning content to the client.

### Reliability

- Hosted target availability: 99.9% after public beta.
- No automatic retry of a non-idempotent future write tool.
- Exponential backoff with jitter for eligible `429` and `5xx` responses.
- Circuit breakers per tenant/provider credential.
- Usage settlement is idempotent.
- A provider outage cannot prevent unrelated connectors from initializing.

### Security

- Strict tenant isolation in database queries, caches, jobs, and encryption context.
- OAuth tokens are issuer-, audience-, resource-, and scope-validated.
- Dynamic client registration is rate-limited and redirect URIs are validated.
- Provider egress allowlists and DNS/IP revalidation protect against SSRF.
- Secrets are encrypted at rest and redacted from logs, traces, errors, and fixtures.
- Tool schemas have bounded strings, arrays, result limits, and time ranges.
- Social content is labeled untrusted to reduce prompt-injection risk.
- Dependency and connector releases are signed and checksummed.

### Accessibility and internationalization

- Dashboard meets WCAG 2.2 AA for core setup and usage flows.
- Preserve source-language text and language codes.
- Translation is opt-in and labeled as derived content.
- Use UTC internally and ISO 8601 timestamps in outputs.

## 15. Success metrics

### Activation

- At least 80% of users starting installation complete MCP authorization.
- Median time from signup/self-host start to first successful tool result is under five minutes.
- At least 60% of activated workspaces connect two or more providers in the first week.

### Quality

- At least 95% tool-call success excluding upstream authentication, quota, and user-query errors.
- At least 99% of returned entities contain a canonical source URL when one exists.
- Fewer than 1% duplicate entities in one paginated logical request.
- Provider and access mode present on 100% of results.

### Trust and cost

- Zero cross-tenant credential or result exposures.
- 100% of billable calls have an estimate and ledger settlement.
- 100% of known deletion events are processed within the connector SLA.
- Content logging remains disabled for at least 90% of workspaces.
- No charge for gateway validation errors or upstream `5xx` failures.

### Developer ecosystem

- A new conventional read-only connector can pass the SDK test suite within one working day after API access exists.
- Public connector compatibility tests cover authentication, pagination, errors, budgets, retention, and source links.
- At least ten community connectors are available before general availability.

## 16. Connector roadmap: the broader possible catalog

“All connectors” is an extensibility goal, not a promise that every platform ships in V1. Any connector requires API availability, authentication, policy review, a maintenance owner, and passing the compatibility suite.

### P0: launch connectors

- Reddit.
- X.
- YouTube.
- LinkedIn Official.
- One licensed professional-data provider.

### P1: parity with the observed hosted-aggregator category

| Family | Candidate connectors/capabilities |
| --- | --- |
| Web search | Exa, Brave Search, Tavily, Bing/Web Search providers |
| Web extraction | Context.dev, Firecrawl, Apify web actors, generic URL fetch/readability |
| People and companies | Crustdata, Fiber, People Data Labs, Apollo, Crunchbase-compatible providers |
| Local businesses | Google Places, Yelp Fusion, OpenStreetMap/Nominatim |
| Social extraction | Apify Actors for approved use cases, Meta Ad Library APIs, public platform APIs |
| Financials | Financial Datasets, SEC EDGAR, FRED, market-data providers |
| Travel | Jinko, Amadeus, Duffel, flight/hotel inventory providers |
| Podcasts | Particle, Listen Notes-compatible providers, RSS/podcast-index search |

### P2: open and developer data

- Bluesky and AT Protocol.
- Mastodon and ActivityPub servers.
- Hacker News.
- Stack Exchange.
- GitHub, GitLab, and GitHub Discussions.
- npm, PyPI, crates.io, Maven Central, and Docker Hub.
- Wikipedia and Wikidata.
- arXiv, Crossref, OpenAlex, Semantic Scholar, and PubMed.
- GDELT and government open-data catalogs.
- Domain/RDAP, certificate-transparency, and DNS datasets.

### P3: authorized private workspace data

- Google Drive, Gmail, Calendar, and Sheets.
- Slack, Microsoft Teams, and Discord.
- Notion, Confluence, Linear, Jira, and Asana.
- GitHub private repositories and organization data.
- HubSpot, Salesforce, Airtable, and common CRMs.
- Stripe, Shopify, and commerce back offices.
- Cloud logs and observability providers.

Private-data connectors require stricter user authorization, per-tool approval, and data-loss prevention. They are a separate product phase from public social research.

### Conditional connectors

TikTok, Instagram, Facebook, Threads, Discord public communities, Amazon, job boards, and other restricted platforms are added only when an official API or a provider agreement clearly permits the intended agent use. They must not be promised solely because a scraper exists.

## 17. Connector prioritization rubric

Score each proposed connector from 1–5 on:

- User demand.
- Unique value beyond web search.
- Official API or licensable provider availability.
- Predictable cost and rate limits.
- Policy and retention feasibility.
- Structured output quality.
- Authentication complexity.
- Maintenance burden.
- Cross-platform workflow value.
- Availability of reliable test fixtures.

A connector cannot reach “verified” status with a failing score on legal access, deletion compliance, tenant isolation, or provider attribution, regardless of total score.

## 18. Primary user experience

### First-run flow

1. User deploys OpenContext or creates a hosted workspace.
2. User selects Reddit, X, YouTube, or Professional Data.
3. Dashboard explains official/provider mode, required credentials, expected costs, scopes, retention, and limitations.
4. User connects an API key or completes provider OAuth.
5. User selects tools and budgets.
6. Dashboard generates a client-specific MCP installation command or prompt.
7. Client completes OpenContext OAuth.
8. A non-billable connection check confirms enabled tools.
9. User starts a new client session and runs a suggested read-only query.

### Example prompt

> Find the most substantive Reddit discussions, X conversations, and YouTube videos about local-first AI tools from the last 30 days. Return source links, engagement metrics, and disagreements. Do not use LinkedIn unless a licensed professional-data connector is enabled. Spend no more than $1.00 in upstream API costs.

### Result experience

- The agent receives structured data and source URLs.
- The user can inspect which provider fulfilled each tool call.
- The dashboard shows estimated versus settled cost and quota.
- Clicking a usage item reveals timing and metadata, not stored result content unless logging was explicitly enabled.

## 19. Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Reddit rejects commercial access | Reddit connector unavailable in hosted mode | Launch BYOK/self-hosted only after approval; offer licensed-provider mode |
| X costs make broad search expensive | Unexpected spend and churn | Conservative defaults, cost estimates, hard budgets, 24-hour dedup awareness |
| YouTube search quota exhaustion | Search becomes unavailable | Batch enrichment, uploads-playlist traversal, quota ledger, query limits |
| Public transcript extraction conflicts with YouTube policy | Credential revocation or legal exposure | Official owner-only mode; separate licensed provider review; no transcript corpus |
| LinkedIn lacks generic public search access | Core promised use case cannot ship directly | Split official and licensed-provider connectors; never market provider data as official |
| Tool catalog becomes too large | Lower agent tool-selection accuracy and context bloat | Workspace tool sets, catalog meta-tools, lazy discovery, namespacing |
| Social content contains prompt injection | Agent manipulation or data exfiltration | Label untrusted content, isolate content fields, limit outbound tools, document host safeguards |
| Provider schema changes | Broken tools | Versioned adapters, contract tests, canary health checks, pinned releases |
| Cached deleted content remains visible | Policy violation | Short TTLs, compliance events/jobs, purge queue, deletion SLA metrics |
| Open-source users enable risky adapters | Reputational risk | Verified/community separation, clear warnings, no hosted activation, signed manifests |

## 20. Milestones and exit criteria

### Milestone A: gateway alpha

- OAuth-protected remote MCP endpoint works in Codex, Claude, and one additional client.
- Connector SDK, registry, tool policies, and result envelope are stable.
- Usage ledger and BYOK secret handling pass security tests.
- Docker Compose install completes from a clean machine.

### Milestone B: YouTube and X private beta

- Official API search and detail tools pass acceptance criteria.
- Cost/quota estimates and budgets work end to end.
- Deletion/compliance test harness is operational.
- At least ten users complete real research tasks.

### Milestone C: Reddit and professional-data beta

- Reddit access basis is documented and approved for the offered deployment mode.
- One professional-data provider agreement permits intended tool output and agent use.
- LinkedIn Official and Professional Data tools are visibly distinct.
- Provider-only tools are dynamically hidden when unavailable.

### Milestone D: public beta

- All P0 connector acceptance criteria pass.
- Privacy policy, provider disclosures, subprocessor list, retention table, and acceptable-use policy are published.
- No unresolved critical/high security findings.
- Usage, budget, connector health, and deletion dashboards are available.
- Migration and connector-version rollback are documented.

## 21. Open product decisions

- Apache-2.0 versus AGPL-3.0 licensing for the gateway and connector SDK.
- Whether the hosted beta is BYOK-only or includes managed provider credits.
- Which Reddit access arrangement is permitted for commercial hosted use.
- Which licensed provider can legally fulfill professional-profile and company research.
- Whether any provider can contractually supply public YouTube transcripts for agent responses.
- Whether normalized cross-platform analytics are allowed for each provider and how they must be labeled.
- Initial hosted pricing: infrastructure fee, usage pass-through, or transparent markup.
- Whether community connectors execute in-process, isolated workers, or per-connector containers.
- Which identity provider is the default self-hosted OAuth deployment.
- Whether the project accepts connectors whose source is open but whose upstream API is proprietary.

## 22. Definition of done for V1

V1 is complete when a user can self-host OpenContext, connect at least YouTube and X with their own credentials, optionally enable approved Reddit and professional-data modes, add one remote MCP URL to an agent, discover only authorized read tools, run a cross-platform research prompt within a hard budget, receive cited structured results, and verify that the gateway retained no prompt or result content by default.

The release must make unsupported capabilities obvious. In particular, it must not claim generic official LinkedIn public-profile search, arbitrary official YouTube transcript access, or unrestricted Reddit commercial access.
