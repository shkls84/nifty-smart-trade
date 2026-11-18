# NST v0.4.0-integrated1 — rolling historical audit correction

This package is based on the dev6 source and preserves all existing routes and research-only fail-closed rules.

Changes:
- Replace fixed November 11/12/13/16 2026 dates in multi-session continuity, disk persistence sync, and Supabase sync with last four completed eligible exchange-local sessions.
- Return checked session dates in continuity and readiness audit reports.
- Keep all broker-history verification, quote freshness and certification blockers intact.
- Add regression tests for rolling dates, weekend and 2026 NSE listed holiday.

This is NOT a certified manual trading release. No live Upstox/Render testing was performed in this local environment. No trading execution is enabled; entry/SL/targets remain gated.

Deploy only after reviewing env vars and existing persistent data. Check `/health`, `/api/multi-session-continuity`, `/api/signal-readiness-audit`, and `/api/auto-trade-plan` after deployment. The historical endpoints make multiple broker calls and should be used sparingly.
