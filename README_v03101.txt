NST v0.3.10.1 — Deployment Consistency & Cache Diagnostics Verification

Based on full NST v0.3.10 source ZIP. No dashboard or trading-signal changes.

Important finding: The original v0.3.10 ZIP ALREADY included
GET /api/upstox-cache-status and FastAPI OpenAPI version 0.3.10.
The observed live /openapi.json reported 0.3.9 and omitted that route,
while /health reported 0.3.10. This is consistent with mixed/stale deployment
or different served app instances, but the root cause cannot be proven offline.

Changes:
- Bump app + /health version to 0.3.10.1.
- Add health contract flags for diagnostics route and OpenAPI version.
- Add route/OpenAPI/health/cache-read-only contract tests.
- Preserve all existing cache logic and NO_TRADE safeguards.

After deploying all extracted files to repository root, check:
  /health  -> version 0.3.10.1, diagnostics_route_registered true
  /openapi.json -> info.version 0.3.10.1 and /api/upstox-cache-status path
  /api/upstox-cache-status -> JSON counters

If /health and /openapi.json still disagree, inspect Render service Start Command,
working directory, branch/commit, multiple workers/instances, and deployment logs.
Health version alone cannot prove all served workers share identical code.

All 54 repository tests passed locally. Warnings: FastAPI on_event deprecated.
