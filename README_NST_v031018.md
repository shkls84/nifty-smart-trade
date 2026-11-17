# NST v0.3.10.18 — Zero-range candle validation fix

- Resolves mismatch: `audit_candles` accepts a valid OHLC bar with `high == low`, while `patterns()` previously threw `ValueError`. Zero-range bars now produce no candlestick pattern and remain valid for indicator calculations.
- `inspect_day` wraps validation exceptions with sanitized stage labels for troubleshooting; the multi-session endpoint reports the stage.
- No changes to dashboard, order execution, broker credentials, or signal activation. `NO_TRADE` stays enforced.
- The actual cause of the Nov 13 production ValueError remains to be verified after deployment; this is a code-confirmed candidate, not a claim about broker candle contents.
- Upload **all files inside** `nifty-smart-trade-main` to repository root. Verify `/health`, then `/api/multi-session-continuity`.
