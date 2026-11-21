# NST R1 Batch 3 + Batch 4 — integrated candidate

Base: user-supplied `nifty-smart-trade-main (8).zip` (19 November 2026).
Integrated the research-only Batch 3 indicative levels and Batch 4 defensive validation into the existing NST FastAPI source. Preserved existing `/api/manual-signal-diagnostics` and `/api/auto-trade-plan` routes and broker expiry auto-discovery. Accepted FastAPI `date` objects at the diagnostic boundary; kept malformed input fail-closed. Updated legacy test fixture with valid OI and future expiry rather than weakening safety rules.

Test command: `python -m pytest -q` — 154 passed, 4 deprecation warnings in local environment.

IMPORTANT: This is a full-source integration candidate, NOT deployed, NOT certified for live trades. `NO_TRADE` remains mandatory; `entry`, `stop_loss`, and actionable `targets` remain blank. The indicative scenario is NOT an order. Broker quote timestamp provenance, independent reconciliation, replay/forward validation, live deployed endpoint testing, and actual signal enablement remain pending. Do not treat as production-ready. Credentials are not included or validated.
