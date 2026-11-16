NST v0.3.10.2 — Cache Reuse & TTL Diagnostics

Changes:
- Added cache_misses and expired_entries counters.
- Added cache_keys_count, cache_entry_ttl_remaining_seconds and intraday_cache_ttl_seconds diagnostics.
- Intraday Upstox candle cache TTL: 30s during regular NSE trading hours (configurable, capped at 60s), 900s outside session (configurable, capped at 3600s). Weekends treated as outside session. No unverified holiday is assumed.
- Existing singleflight, cooldown, 2s pacing and NO_TRADE safeguards unchanged.
- /health and OpenAPI now report 0.3.10.2.
- Added regression tests for repeated requests, TTL and expiry.

Limitations: process-local cache only; multi-worker sharing requires external cache. This does not validate rate-limit prevention on Render. Intraday TTL does not guarantee underlying Upstox freshness. Session-aware TTL uses clock/weekdays only, not exchange holiday calendar. Historical backfill, durable persistence, independent reconciliation, options validation remain pending.

Deployment: extract ZIP and upload contents of nifty-smart-trade-main/ to GitHub repository root. After Render deployment check /health, /api/upstox-cache-status and /api/mtf-summary.
