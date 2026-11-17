# NST v0.3.10.13 — Historical Data Recovery Diagnostics

Adds allowlisted diagnostics for Upstox V3 and V2 historical candle requests: HTTP status, upstream HTTP status, normalized error code and retry-after where provided. Raw API response, access tokens, instrument URL, and exception messages are never exposed. No synthetic candles, no order execution, and no signal activation. Dashboard unchanged.

## Deployment
Extract ZIP, upload **all files inside** `nifty-smart-trade-main/` to the GitHub repository root (same directory as `main.py`), commit, wait for Render deployment. Verify `/health` version `0.3.10.13`, then call `/api/history-recovery-gate?trading_date=2026-11-10`. Share the `sources` section for diagnosis. This release does not guarantee data recovery.
