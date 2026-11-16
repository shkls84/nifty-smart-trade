# NST v0.3.10.8 — Historical Indicator Continuity Diagnostics

New read-only `GET /api/indicator-continuity-readiness?previous_sessions=4` uses existing bounded historical backfill to compute EMA9/21/50, RSI14, MACD, ATR14 continuity across closed 1m/5m/15m candles. Reports per-timeframe readiness, missing historical sessions, data quality and conservative readiness flags. `signal_ready=false`, `decision=NO_TRADE`, no automated orders or paper entries. Upstox historical access and Render persistent storage still need live verification.
