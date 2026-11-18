# NST v0.4.0-dev5 — Auto Trade Plan Diagnostics

Adds GET /api/auto-trade-plan and a dashboard panel with automatically discovered expiry and observed CE/PE candidate strike. No date selection required.

**Safety:** This is read-only research. Entry, SL, T1, T2, T3 stay blank until quote provenance/freshness, independent history reconciliation, warm-up, and live end-to-end certification are implemented and verified. Never place a trade based on observed candidate strike.

Backend endpoint refreshes the broker chain on request; frontend polls every 60 seconds during market hours. Live broker behavior has not been verified by local tests.
