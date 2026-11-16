# NST v0.3.10.3 — Manual Paper Journal Foundation

Research only. No live order placement, no broker integration for paper fills, no automatic signal generation.

## API
- GET `/api/paper/status`: journal status and safety flags.
- POST `/api/paper/trades`: manually record a simulated option entry. Required fields: `option_type` (CE/PE), `strike`, `expiry` (YYYY-MM-DD), `entry_price`, `stop_loss` (5–8% below entry), `target1`, `target2`, `target3` (ascending), `quantity`, `quote_time` (ISO timestamp with timezone), `quote_source` (label). Entry quote is user-supplied and **not verified**.
- GET `/api/paper/trades`: up to 200 entries.
- POST `/api/paper/trades/{id}/marks`: manually mark a premium observation. Fields: `premium`, `observed_at` (timezone-aware ISO timestamp), `source`. Reports unrealized P&L and observed threshold crossings but **does not auto-fill or auto-exit**.
- POST `/api/paper/trades/{id}/close`: manually record an exit premium and timestamp; no real execution.
- GET `/api/paper/performance`: paper P&L before costs, wins, losses, win rate.

## Important limitations
- **Local SQLite is not durable on Render ephemeral filesystem.** To preserve data across deploys/restarts, configure `NST_PAPER_DB_PATH` on a mounted persistent disk or migrate to a durable database. Do not rely on this build for multi-worker writes, audit-grade data retention or forward-test performance evidence.
- No independent option quote verification, timestamp synchronization with exchange, slippage/fees, market order book or automatic stop/target execution. These must be implemented and tested before live-market paper testing is treated as validated.
- A quote supplied by the user is recorded as such. Do not interpret it as a validated market fill.
- `/health` uses `getattr(r, 'path', None)` to avoid `_IncludedRouter` AttributeError.
- Existing dashboard HTML and other endpoints unchanged.

## Test
`python -m pytest -q`
