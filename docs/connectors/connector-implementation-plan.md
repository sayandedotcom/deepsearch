# Connector Implementation Plan

Use this plan for future connector implementations. The goal is to keep every connector
consistent across docs, manifests, runtime behavior, MCP exposure, tests, and operational
notes without repeating decisions from scratch.

## 1. Define The Boundary

Create `docs/connectors/<connector>/plan.md` before implementation. It should state:

- provider and official API surface;
- supported access modes;
- representative product workflows mapped to the exact tools and data sources that can
  fulfill them;
- tools included in the first implementation;
- tools deliberately deferred;
- credentials required for local, test, and production use;
- rate limits, quota units, or billing-relevant usage buckets;
- the semantics of product counters such as records found, returned, evaluated, and matched;
- data that must not be scraped, inferred, stored, or exposed.

Prefer official provider APIs. If scraping, browser automation, or a third-party data
provider is required, document the compliance reason and gate it behind an explicit
access mode.

When copying a workflow from another product, inspect its public connector catalog,
privacy/terms, and provider documentation before assuming the UI label names the backend.
Record separately:

- the user-facing source/network label;
- the actual API/data provider;
- which statements are verified and which backend-routing details are only inferred;
- the exact provider endpoints needed for each demonstrated capability.

If official APIs and licensed providers have materially different provenance or permitted
uses, implement separate connector IDs, tool prefixes, credentials, policies, and result
boundaries. Never use an official provider's brand for third-party data. Check whether the
official provider's terms prohibit combining official and non-official data in the same
application; separate manifests alone may not be sufficient isolation.

For restricted data, plan the exact agent/MCP display and onward-transfer behavior. A
successful API call does not prove that returning the data to a remote model or client is a
permitted use.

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

For paid or plan-gated APIs, also expose:

- a pinned provider API version;
- a deployment-wide per-call credit/cost ceiling that callers may lower but cannot raise;
- separate false-by-default flags for sensitive or expensive endpoint families;
- a documented integer usage unit for fractional credits (for example milli-credits).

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

For provider-neutral connectors, put live adapters under `providers/`, keep one capability
per independently licensed endpoint family, and ship a runtime provider factory. An
installed adapter should work through MCP without test-only dependency injection. The
provider factory must fail closed for unknown provider IDs and missing credentials.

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
- Attribute every result to the actual API provider even when source URLs point at a
  different network.
- Put sensitive fields such as business contacts or public post engagers in narrowly scoped,
  separately gated tools. Ordinary enrichment normalizers must continue dropping them.
- Distinguish a person's complete activity history from engagement on one explicitly
  supplied public post.

## 5. Expose Through MCP And API

Register the connector manifest with the app-facing connector registry or API surface.
The MCP layer should expose:

- `tools/list` from the connector manifest;
- `tools/call` routed to `Connector.execute`;
- structured successful results;
- typed connector errors with `isError: true`;
- readiness failures for missing or invalid required credentials.

Readiness may prove configuration, adapter installation, and credentials are present. It
must not claim that a plan-gated endpoint is entitled unless the provider exposes a safe,
free permission check that was actually performed. Document an operator check such as an
endpoint-permissions API when available.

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
- paid-call rejection before the HTTP client is invoked when the credit ceiling is too low;
- provider request-body mapping for every sensitive/plan-gated endpoint;
- sensitive-field allowlisting, including fixtures containing personal fields that must not
  leak;
- runtime provider-factory, readiness, and capability-filtered MCP discovery;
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
provider endpoint permissions, credit units/ceilings, sensitive feature flags, and
verification. Explicitly say whether a live smoke test ran and which capabilities the
selected provider does not advertise; never synthesize unsupported data to fill a generic
contract.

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
