NST v0.3.10 — API rate-limit protection, process-local cache diagnostics and pacing.
Existing get_json singleflight and 429 cooldown preserved. All 1m consumers share the same Upstox request key.
New endpoint: /api/upstox-cache-status (no credentials exposed).
Default intraday cache 30s (max 60s); dated history 600s; option chain 10s.
Minimum 2 seconds between distinct upstream calls per Python worker.
IMPORTANT: Render with multiple workers/instances does not share memory. Use 1 worker or Redis for a distributed cache/rate budget.
Cached candles are never served past TTL; endpoint observations must separately enforce exchange candle freshness.
Still research-only NO_TRADE. No live Upstox validation in local tests.
