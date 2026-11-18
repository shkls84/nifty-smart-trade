# NST v0.4.0-dev2 — Manual Signal Diagnostics (research-only)

Adds `/api/manual-signal-diagnostics?expiry_date=YYYY-MM-DD`.
This endpoint fetches current 1m candles and option chain from Upstox, derives closed 5m/15m observations, selects an **observation-only** ATM candidate when both trends align, and reports explicit blockers.

**It never returns executable CE/PE trades**: `decision=NO_TRADE`, `signal_ready=false`, `entry=null`, `stop_loss=null`, `targets=[]` until separately validated real-time quote timestamps, broker provenance, replay tests, and failover controls are implemented. This is intentional; do not bypass blockers to make live trades.

## Deployment
Upload all extracted source files to the GitHub repository root. Render Free is supported; no disk needed for this endpoint. Keep existing secrets in Render environment variables; never add secrets to GitHub. No new dependency required. Existing dashboard unchanged.

## Tests
`python -m pytest -q test_manual_signal_engine.py`.

## Remaining work
Fresh quote timestamp validation, expiry/session gating, premium price discovery, risk model with verified 5–8% stop loss and three targets, integration/backtesting, persistent trade state, secure recovery testing, and live paper validation.
