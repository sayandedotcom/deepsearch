# Phase Plan

## Phase 1: Connector Proof

Goal: prove one full path from API request to normalized connector result.

Scope:

- Connector SDK contract.
- Connector manifests.
- YouTube connector first.
- MCP Streamable HTTP transport.
- Basic integration tests with mocked upstream responses.

Out of scope:

- Authentication.
- Quotas.
- Usage ledger.
- Caching.
- Multi-tenant billing.

## Phase 2: Connector Coverage

Goal: add Reddit, X, and LinkedIn-provider integrations behind the same connector contract.

Scope:

- Provider-specific clients.
- Rate-limit aware retries.
- Normalized citation/result envelopes.
- Contract tests per connector.

## Phase 3: Platform Controls

Add these only after connector behavior is tested:

- Authentication.
- Quotas.
- Usage ledger.
- Caching.
- Audit logs.
- Tenant-level connector credentials.
