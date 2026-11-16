NST v0.3.7 - Historical Backfill + Indicator Readiness (RESEARCH ONLY)

Changed: main.py, dashboard.html
Added: history_backfill.py, test_history_backfill.py
All other v0.3.6 project files retained.

Endpoints:
  /health                         -> version 0.3.7
  /api/history-readiness          -> 4 previous weekday sessions + current intraday
  /api/history-readiness?previous_sessions=2
  /api/mtf-summary                -> unchanged intraday diagnostic

Backfill reads Upstox historical 1m REST for each previous weekday. A session
must have exactly 375 complete 1m bars and pass internal quality checks to
be included. Holidays, half-days, and API errors are reported as unavailable
or incomplete, not fabricated. 5m/15m candles are derived from verified
contiguous groups, aligned to NSE 09:15 IST. Indicators include EMA9/21/50,
RSI14 and MACD line (not signal/histogram).

OPTIONAL SQLITE PERSISTENCE:
  Set NST_HISTORY_DB_PATH=/var/data/nst_history.sqlite only if your Render
  service has a durable disk mounted at /var/data. Without this env var,
  persistence is DISABLED. The on-demand endpoint may call Upstox repeatedly,
  and upstream rate limits may apply. Persistence is process-local SQLite,
  not yet multi-instance safe. No scheduler, no automated orders.

IMPORTANT LIMITATIONS:
  * Not independently reconciled with a second market data provider.
  * No market holiday calendar: prior weekdays may be market holidays.
  * Only complete 375-minute NSE sessions are accepted for history.
  * No option premium/liquidity/expiry validation or signal enablement.
  * No real-money trading readiness claim.
  * This endpoint is an on-demand diagnostic, not an automatic backfill job.

TESTS:
  python -m pytest -q test_history_backfill.py test_mtf_engine.py test_mtf_summary.py
  12 passed locally (2026-11-16).

DEPLOY:
  Extract ZIP, upload CONTENTS of nifty-smart-trade-main/ to repository ROOT.
  Confirm /health version 0.3.7, then open /api/history-readiness.
