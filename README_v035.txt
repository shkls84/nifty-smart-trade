NST v0.3.5 — Multi-Timeframe Observation Foundation

Replace/add these files at the repository root:
- main.py (replace)
- dashboard.html (replace; version label only)
- mtf_engine.py (NEW)
- test_mtf_engine.py (NEW, optional test)

Do NOT replace other files. No broker orders or trade signals are enabled.
New endpoint: /api/mtf-observation
It fetches exchange API 1m candles once and builds complete, aligned 1m/5m/15m observations.
Incomplete or gapped bars are excluded. Output is research-only; no database persistence,
independent reconciliation, option premium or trade readiness.
Existing dashboard 5m/15m cards still use /api/overview: endpoint wiring is a future step.
The 15m indicator EMA50 needs 50 full 15m bars, not available from one intraday session.
Tests: python -m unittest test_mtf_engine -v
