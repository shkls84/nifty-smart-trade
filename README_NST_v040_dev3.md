# NST v0.4.0-dev3 — Manual Diagnostics Dashboard Integration

This build adds a visible read-only Manual Signal Diagnostics panel and wires it to the existing `/api/manual-signal-diagnostics?expiry_date=YYYY-MM-DD` endpoint. Select a valid expiry in Option-Chain Diagnostics and click **Run Signal Diagnostics**. The panel shows observed directional candidate, observed strike, 5m/15m trends and blocking reasons. The Trade Signal & Execution Plan remains NO TRADE and blank until a separately certified engine is implemented.

**No real trading, no auto trading, no promised signals.** Existing dashboard preserved. Compatible with Render Free; no persistent disk required for this diagnostic.

## Deployment
Extract the ZIP; upload **all contents inside `nifty-smart-trade-main`** to GitHub repo root, keeping existing environment secrets on Render. Confirm deployment is Live, `/health` reports `0.4.0-dev3`, then inspect with an expiry during NSE trading hours. API access may fail when Upstox credentials/permissions are invalid or broker API is unavailable; this is correctly fail-closed.

## Outstanding
Real-time quote timestamp/provenance validation, historical reconciliation in current signal path, end-to-end replay certification, entry/SL/target validation, persistence and independent disaster recovery verification. No deployment or live broker test was performed locally.
