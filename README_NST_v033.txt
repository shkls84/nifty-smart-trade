NST v0.3.3 — Early Monitor REST OHLC Integration

Changes:
- /api/early-monitor reads audited Upstox 1-minute REST OHLC via the same fetch_candles + audit_candles path as /api/candle-quality.
- Uses closed bars only; previous 5 closed bars compared with latest closed bar, no future/partial bars.
- Requires >=30 closed bars, no quality flags, current NSE regular session, fresh OHLC, fresh WebSocket feed.
- Remains research-only and NO_TRADE even for observed breakouts.
- Historical API failures fail closed with a blocked diagnostic.

Local tests: python -m unittest discover -p 'test_*.py' -q

Limits: no independent exchange reconciliation, no persistence, no real order execution, no 5m/15m integrated confirmation yet. Market-hours validation required after deployment.
