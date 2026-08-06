# Connector Implementation Plan

Use this plan for future connector implementations. The goal is to keep every connector
consistent across docs, manifests, runtime behavior, MCP exposure, tests, and operational
notes without repeating decisions from scratch.

## 1. Define The Boundary

Create `docs/connectors/<connector>/plan.md` before implementation. It should state:

- provider and official API surface;
- supported access modes;
- tools included in the first implementation;
- tools deliberately deferred;
- credentials required for local, test, and production use;
- rate limits, quota units, or billing-relevant usage buckets;
- data that must not be scraped, inferred, stored, or exposed.

Prefer official provider APIs. If scraping, browser automation, or a third-party data
provider is required, document the compliance reason and gate it behind an explicit
access mode.

## 2. Add Configuration

Add an environment-backed config module under:

```text
packages/python/opencontext_connectors/src/opencontext_connectors/<connector>/config.py
```

The config should validate required credentials early and expose:

- access mode;
- provider base URL;
- timeout;
- retry count;
- provider credentials;
- any provider-specific feature flags.

Also update `.env.example` with the required variables and safe defaults.

## 3. Implement The Connector Package

Create a package at:

```text
packages/python/opencontext_connectors/src/opencontext_connectors/<connector>/
```

Expected modules:

- `__init__.py` exports the public connector, config, and manifest.
- `client.py` contains the provider HTTP/API client with dependency injection.
- `config.py` loads and validates environment-backed settings.
- `connector.py` implements tool dispatch and composes provider operations.
- `manifest.py` declares MCP tools and JSON input schemas.
- `schemas.py` defines stable output shapes.
- `normalizers.py` converts provider payloads into stable connector results.
- `identifiers.py` parses and validates provider IDs and supported URLs where needed.
- `cursors.py` encodes and validates opaque pagination state where needed.
- `errors.py` maps provider failures to stable connector error codes.
- `quota.py` reports provider request and quota usage where applicable.

Use narrower tools instead of one overloaded catch-all tool. Tool names should be
specific enough for agents to choose correctly.

## 4. Follow The Shared Result Contract

Every tool should return the shared connector result envelope:

```json
{
  "connector": "<connector>",
  "tool": "<tool_name>",
  "items": [],
  "next_cursor": null,
  "has_more": false,
  "missing_ids": [],
  "warnings": [],
  "provenance": {
    "provider": "<provider>",
    "access_mode": "<access_mode>",
    "observed_at": "2026-08-07T00:00:00Z"
  },
  "usage": {
    "requests": 1,
    "quota": []
  }
}
```

Rules:

- Preserve provider IDs and canonical source URLs.
- Do not fabricate missing counters, timestamps, authors, or permissions.
- Return unavailable partial rows through `missing_ids` when partial success is valid.
- Use typed connector errors for invalid input, credentials, permissions, quota,
  rate limits, not found, unsupported capability, and upstream failures.
- Mark provider text as untrusted at the caller boundary.
- Make cursors opaque, versioned, and bound to the original tool/filter shape.

## 5. Expose Through MCP And API

Register the connector manifest with the app-facing connector registry or API surface.
The MCP layer should expose:

- `tools/list` from the connector manifest;
- `tools/call` routed to `Connector.execute`;
- structured successful results;
- typed connector errors with `isError: true`;
- readiness failures for missing or invalid required credentials.

Do not leak provider secrets through readiness responses, logs, cursors, or MCP error
details.

Once more than one connector is executable, app-facing dispatch must be connector-generic:
build `tools/list` from all registered executable manifests and route `tools/call` by
tool ownership instead of hard-coding a single provider. Keep per-connector factories
injectable so tests can use mocked providers without live credentials.

## 6. Add Tests

Add connector tests under:

```text
packages/python/opencontext_connectors/tests/<connector>/
```

Minimum coverage:

- manifest tools and input schemas;
- ID and URL parsing;
- cursor round trips and filter mismatch rejection;
- provider error mapping;
- normalizer behavior for missing optional fields and large counters;
- connector operations using mocked provider responses;
- pagination behavior;
- quota and usage reporting;
- partial-result behavior.

Add API/MCP tests when connector behavior changes app-facing routes. Tests should use
mocked providers by default and must not require live credentials.

## 7. Document The Implementation

After implementation, add:

```text
docs/connectors/<connector>/README.md
packages/python/opencontext_connectors/src/opencontext_connectors/<connector>/IMPLEMENTATION.md
```

`<connector>/README.md` should explain setup and runtime behavior for users/operators.
`<connector>/IMPLEMENTATION.md` should live beside the connector code and summarize
what was actually implemented, key additions, required API keys or tokens, limitations,
and verification.

## 8. Verify Before Commit

Run the relevant checks before committing:

```bash
UV_CACHE_DIR=.uv-cache uv run ruff check .
UV_CACHE_DIR=.uv-cache uv run pytest
pnpm lint
pnpm test
pnpm build
git diff --check
```

If a live provider smoke test is possible, use a restricted test key and a small fixed
request set. Document whether the live smoke test was run.
