# NST v0.3.10.11 — Historical Recovery Gate

Read-only `/api/history-recovery-gate?trading_date=2026-11-10` fetches explicit-date 1m/5m/15m Upstox history and requires 375 complete 1m candles, correct session date and matching broker timeframes. Missing/partial history remains ACTION_REQUIRED; it never invents a market holiday, restores missing candles, or enables trading. This endpoint does not persist recovered data. All decisions remain NO_TRADE; automatic paper/live trading disabled.

Deploy by replacing source files and configuring existing Upstox credentials. Verify `/health` version `0.3.10.11`. Historical data access and live recovery must be verified separately.
