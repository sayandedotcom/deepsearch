# OpenContext

OpenContext is an open-source MCP connector gateway for public and authorized data sources.

This repo uses pnpm and Turborepo for the monorepo, with a Python backend for the API, MCP gateway, worker, and connectors.

## Current Scope

Phase 1 is connector-first:

- YouTube
- Reddit
- X
- LinkedIn through official APIs or licensed provider data

Authentication, quotas, usage ledger, and caching are intentionally deferred until the connector contracts and tests are stable.

## Repository

```text
apps/api        Python FastAPI gateway. MCP transport will live here.
apps/worker     Python worker for long-running connector jobs.
apps/web        Existing Next.js app scaffold. This can become the dashboard.
apps/docs       Existing Next.js docs scaffold.
packages/python Python backend packages and connector SDK.
```

More detail: `docs/architecture/folder-structure.md`.

## Commands

```sh
pnpm dev
pnpm dev:api
pnpm dev:worker
pnpm build
pnpm lint
pnpm test
pnpm test:py
```

## Local Setup

```sh
cp .env.example .env
pnpm install
uv sync --all-packages
```

## Phase Gates

1. Build and test the connector SDK.
2. Implement YouTube as the first real connector.
3. Add MCP Streamable HTTP transport.
4. Add Reddit, X, and LinkedIn-provider connectors.
5. Add authentication, quotas, usage ledger, caching, audit logs, and tenant credentials.
