NST v0.3.6 — MTF Dashboard Integration (research only)

Upload the complete contents of nifty-smart-trade-main/ to the existing repository root, preserving .env secrets on Render. Keep existing Render env vars.

CHANGED: main.py, dashboard.html. ADDED: test_mtf_summary.py. Other files included for a complete compatible snapshot.

/api/mtf-observation: unchanged full research JSON.
/api/mtf-summary: compact 1m/5m/15m diagnostics, quality, indicator readiness and trend observation.
Dashboard CURRENT session now reads the same 1m-derived MTF engine; selected historical dates use legacy /api/overview and are explicitly labelled not MTF-verified. The cards show observation only, quality blocked, stale or insufficient data, not actionable signals.

NOT IMPLEMENTED: multi-day historical backfill, persistence, independent reconciliation, options execution or live CE/PE signals. These remain future milestones and NO_TRADE remains mandatory.

Validate after deploy: /health should report 0.3.6; /api/mtf-summary should have 1,5,15 and decision NO_TRADE; dashboard should show trend observation or guarded state. Test during market hours with live source, not historical snapshots.
