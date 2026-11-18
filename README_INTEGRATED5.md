# NST integrated5: On-demand readiness reconciliation

Adds `GET /api/combined-readiness`, which fetches both the candidate observation and independent historical audit, then merges their blockers. A successful independent historical audit can clear the *displayed* intraday-only warm-up/reconciliation flags in this combined endpoint, but does not certify trading. Durable persistence, quote freshness, and end-to-end certification remain fail-closed.

The existing `/api/auto-trade-plan` is unchanged and remains conservative. Do not poll `/api/combined-readiness` every minute because it can make expensive broker history calls. This is a diagnostic release, not a live trading release.

Tests: `python -m pytest -q` (133 passed in local environment).
