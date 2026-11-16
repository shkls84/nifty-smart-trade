NST v0.3.8 — Historical Calendar Overrides + Advanced Indicators + Optional SQLite Cache

Changes:
- MACD(12,26,9) line/signal/histogram and Wilder ATR(14) added to analyze() for closed candles.
- /api/history-readiness now includes verified_closed_dates_skipped and persistence_durable.
- /api/mtf-summary includes readiness flags for MACD signal/histogram and ATR.
- Dashboard existing ATR field now receives calculated value; UI layout preserved.
- Missing weekday history is NOT automatically called a holiday. Only dates explicitly verified and configured via NST_VERIFIED_MARKET_CLOSED_DATES are skipped.
- SQLite cache remains OPT-IN via NST_HISTORY_DB_PATH. For Render persistence, configure a durable disk mounted at e.g. /var/data and set NST_HISTORY_DB_PATH=/var/data/nst_history.sqlite; only set NST_HISTORY_STORAGE_DURABLE=true after disk is mounted and verified. Render free services may not support persistent disks.
- No trades, orders, or CE/PE recommendations enabled; independent reconciliation still pending.

Deploy: unzip and upload CONTENTS of nifty-smart-trade-main to GitHub repository root. Check /health then /api/history-readiness and /api/mtf-summary. Do not set a guessed market-holiday list.
