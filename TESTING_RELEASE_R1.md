# NST R1 — integrated testing build (21 November 2026)

## Release classification
**DEPLOYABLE FOR DIAGNOSTIC / PAPER-TESTING ONLY. NOT APPROVED FOR LIVE MANUAL TRADE RECOMMENDATIONS OR AUTO ORDERS.**
This is a full application source package, not a production-certified trading engine.

## Evidence
- 168 automated tests passed locally; 4 framework deprecation warnings.
- Expiry validation uses Asia/Kolkata date.
- Manual signal engine exposes broker quote provenance/freshness blockers.
- Quote readiness reuses the signal's quote snapshot when present; regression tests cover consistency and fail-closed behavior.
- Executable entry/SL/targets remain suppressed while exchange quote freshness and independent reconciliation are unverified.
- No real broker order execution was added or enabled.

## Required deployment checks (market hours)
1. Deploy to staging or existing Render service using normal repository workflow; configure secrets in Render, never commit tokens.
2. Check /health, /api/stream-status, /api/live-candles and /api/early-monitor during NSE trading hours.
3. Check /api/manual-signal-diagnostics, /api/option-quote-readiness, /api/signal-readiness-audit and /api/auto-trade-plan.
4. Record request times, exchange timestamps, data gaps, 1m/5m/15m candle agreement with broker, candidate strikes, expiry and actual bid/ask.
5. Verify stale/disconnected feed, expired option, invalid spread, absent volume/OI and duplicate strikes all produce NO_TRADE.
6. Exercise paper journal and historical replay without using real funds; collect multiple forward sessions.

## Outstanding blockers
- Broker quote timestamp provenance not independently certified.
- Market-hours WebSocket / historical reconciliation not independently certified in this environment.
- Full end-to-end manual signal, UI, paper lifecycle and forward results not accepted.
- Automatic execution explicitly OFF; no real-money trading authorisation.

## Test command
`python -m pytest -q`

## Version semantics
Research-only integration candidate. Passing unit tests is not proof of live data quality or trading profitability.
