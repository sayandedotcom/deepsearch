# OpenContext Product Roadmap

OpenContext is an open-source, self-hostable MCP gateway that gives AI agents reliable,
structured access to social and web data through one endpoint.

## Phase 0 — Foundation

**Status:** Complete

- Establish the pnpm/Turborepo and Python workspace.
- Define the connector SDK, registry, API, worker, and project architecture.
- Document the product requirements and connector strategy.

## Phase 1 — YouTube Proof

**Status:** Next

- Build the first complete connector using the official YouTube API.
- Support videos, channels, uploads, comments, and permitted transcripts.
- Expose the connector through MCP Streamable HTTP.
- Validate the connector contract with automated and live smoke tests.

**Outcome:** One production-shaped connector works end to end from an AI client.

## Phase 2 — Multi-Connector Research

- Add Reddit, X, and LinkedIn-compatible connectors.
- Normalize results, citations, pagination, errors, and provider usage.
- Support cross-platform research through one MCP endpoint.

**Outcome:** OpenContext delivers its core multi-source research experience.

## Phase 3 — Platform Controls

- Add authentication and workspaces.
- Add secure connector credentials and BYOK support.
- Add quotas, usage ledger, caching, audit logs, and retention controls.

**Outcome:** The gateway is safe and practical for multiple users and teams.

## Phase 4 — Open-Source Alpha

- Provide Docker-based self-hosting and clear setup documentation.
- Add connector configuration and health visibility in the dashboard.
- Publish contribution guidelines, connector templates, and release automation.

**Outcome:** Developers can deploy, use, and extend OpenContext independently.

## Phase 5 — Hosted Beta

- Launch a managed OpenContext service.
- Add onboarding, OAuth connection flows, usage visibility, and billing.
- Improve reliability, observability, support, and compliance operations.

**Outcome:** Users can connect their AI client without operating infrastructure.

## Phase 6 — Ecosystem and Scale

- Expand the connector catalog based on community and customer demand.
- Support third-party connector packages and capability discovery.
- Add enterprise deployment, policy, regional, and reliability options.

**Outcome:** OpenContext becomes an extensible connector layer for AI applications.

## Release Order

```text
Foundation
    → YouTube proof
    → Reddit, X, and LinkedIn coverage
    → Authentication, quotas, ledger, and caching
    → Open-source alpha
    → Hosted beta
    → Connector ecosystem
```

Connector implementation plans:

- [YouTube](../connectors/youtube/plan.md)
- [Reddit](../connectors/reddit/plan.md)
- [X](../connectors/x/plan.md)
- [LinkedIn](../connectors/linkedin/plan.md)
- [Crustdata](../connectors/crustdata/plan.md)
