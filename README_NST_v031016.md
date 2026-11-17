# NST v0.3.10.16 — Multi-Session Historical Evidence

GET `/api/multi-session-continuity` checks 11, 12, 13, 16 November 2026 in one call. It fetches Upstox historical 1m/5m/15m bars, audits 375 one-minute bars per session, reconciles derived 5m/15m against broker responses, and reports whether matching records are present in configured SQLite storage.

The NSE calendar only proves *listed holidays*; a weekday not listed is not independently verified as an open session. The endpoint explicitly does **not** certify indicator continuity or signal readiness. Always NO_TRADE. No order execution.

Upload all ZIP contents inside `nifty-smart-trade-main/` to GitHub repository root. Verify `/health` reports 0.3.10.16, then visit `/api/multi-session-continuity`.
