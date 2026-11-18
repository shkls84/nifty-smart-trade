# NST v0.4.0-dev6 — Historical Evidence Audit

- GET `/api/signal-readiness-audit` explicitly audits the existing multi-session broker evidence pipeline. No automatic polling of this expensive endpoint.
- Separately reports historical reconciliation, indicator continuity, and durable history status.
- Fail-closed on exceptions, without disclosing exception text or credentials.
- Always returns `NO_TRADE` until quote freshness and live end-to-end certification are validated.
- Fixes `/health` version mismatch; OpenAPI and health now both report dev6.

**Not yet solved:** broker quote provenance/freshness, full forward replay certification, and automatic actionable entry/SL/targets. No trade execution.
