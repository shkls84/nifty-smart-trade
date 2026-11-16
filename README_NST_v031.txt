NST v0.3.1 - research-only quality diagnostic update

Based on local NST v0.3.0 archive (not live GitHub repository).
Preserves v0.2.6-style dashboard. No broker orders, no trade signals.

New: GET /api/candle-quality?interval=1 (also 5 or 15)
- Retrieves Upstox REST intraday OHLC, not sampled WebSocket ticks.
- Excludes unfinished bars by timestamps.
- Reports duplicates, invalid OHLC, intraday session gaps, and insufficient history.
- Does NOT claim independent exchange reconciliation or persistent storage.
- 'ready_for_early_monitor' is ONLY a diagnostic history/quality indicator,
  NOT permission to generate a trading signal.

11 offline tests pass. No live Upstox integration test performed.

Deploy: upload/replace the project files on the existing GitHub repository,
keeping Render start command and UPSTOX_ACCESS_TOKEN secret unchanged.
Check /health for version 0.3.1 and /api/candle-quality?interval=1.
Do not enable real-money trading.

NEXT: persistent storage, REST-vs-stream reconciliation, backfill across
sessions, market calendar, and full strategy/option-chain validation.
