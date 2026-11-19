NST Supabase Read-only Status Diagnostic

Upload only main.py and supabase_diagnostics.py to the GitHub repository root.
The test file test_supabase_diagnostics.py is optional for deployment.
Render redeploys automatically after commit.

Open https://nifty-smart-trade.onrender.com/api/supabase/status

Status interpretation:
NOT_CONFIGURED: credentials not detected in app environment.
AUTH_REJECTED: credentials were rejected; check Render environment privately.
TABLE_UNAVAILABLE: expected nst_historical_candles table is not accessible.
TABLE_ACCESS_VERIFIED: read-only connection and table access passed, NOT durable history certification.

No automatic trades, paper entries, data writes, or trading permission are added.
Never share credentials or screenshots with revealed values.
