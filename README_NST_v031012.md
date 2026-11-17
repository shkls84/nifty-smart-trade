# NST v0.3.10.12 — Historical source fallback

`GET /api/history-recovery-gate?trading_date=2026-11-10` now tries the Upstox V2 historical candle API for each interval **only if** the V3 response is empty. The report includes per-interval source and fallback status. No synthetic candles, no holiday inference, no signal enablement, and no order execution. V2 may also return no data or fail due to availability/permissions; this is reported as `EMPTY` or `UNAVAILABLE` and the recovery gate stays `ACTION_REQUIRED`.

This is a bounded fallback, **not proof of history recovery**. Data persistence and an independently verified exchange calendar remain outstanding. Never use the endpoint as a real-money trade signal.
