NST v0.3.2 — Historical API Reliability (research only)

Changes from v0.3.1:
- Process-local request caching (historical candles 60s default, adjustable NST_CANDLE_CACHE_SECONDS).
- Concurrent identical REST requests share one upstream request (single-flight).
- Upstox HTTP 429 triggers a bounded cooldown; honors Retry-After when supplied.
- During cooldown the app returns HTTP 503 with structured UPSTREAM_COOLDOWN and Retry-After instead of hammering Upstox.
- No automatic retries, no trading activation, no UI changes.
- Health version is 0.3.2.

Verified locally: 14 pytest tests passed (including 3 new rate-limit tests).
Not yet verified: real Upstox request quota behavior, deployment, live candles, database persistence, cross-worker rate coordination.

Deployment: extract ZIP; upload all project files to existing GitHub repo root, preserving existing environment variables. Render auto-deploy or manual deploy, then check /health and /api/candle-quality?interval=1 once. If Upstox still returns rate-limit errors, inspect provider quota and Render logs; avoid repeated refreshes. Multiple Render workers/instances require shared cache and distributed rate limiting.
