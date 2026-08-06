# Folder Structure

OpenContext starts as a modular monorepo. Keep it modular first, then split services only when scaling pressure is real.

```text
apps/
  api/                  Python FastAPI gateway. MCP transport will live here.
  worker/               Python background jobs for long-running connector work.
  web/                  Existing Next.js app. Can become the dashboard.
  docs/                 Existing Next.js docs app.

packages/
  python/
    opencontext_core/             Runtime settings and shared backend primitives.
    opencontext_connector_sdk/    Connector contracts, manifests, shared result models.
    opencontext_connectors/       Reddit, X, YouTube, LinkedIn connector implementations.
  ui/                            Existing shared React UI package.
  eslint-config/                 Existing JS lint config.
  typescript-config/             Existing TS config.

docs/
  architecture/          Design notes and service boundaries.
  roadmap/               Phase gates and delivery plan.

infra/
  docker/                Local and production deployment assets.
```

Rules:

- Apps compose packages; packages do not import from apps.
- Connectors depend on `opencontext_connector_sdk`, not on FastAPI, database code, auth, or billing.
- Auth, quotas, usage ledger, and cache are phase-two platform layers after connector contracts pass tests.
- MCP request handling should call connector services through a stable internal interface, not directly through vendor SDKs.
