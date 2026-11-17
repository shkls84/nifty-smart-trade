# NST v0.3.10.17 — Validation Diagnostics and Indicator Continuity

- Adds `validation_stage`, safe `validation_error` and source candle counts for date-scoped validation exceptions.
- Evaluates EMA9/21/50, RSI14, MACD and ATR14 warm-up over 1m/5m/15m across all four reconciled sessions.
- Reports `indicator_continuity_verified=false` if any session fails; does not fabricate missing candles.
- Does not certify historical persistence, premium provenance, or real trading readiness.
- Trading remains `NO_TRADE`, research-only; existing dashboard unchanged.

Endpoint: `/api/multi-session-continuity`.
