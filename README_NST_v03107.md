# NST v0.3.10.7 — Broker Provenance and Paper Observation Reliability

- Conservative quote provenance diagnostics at `GET /api/paper/quote-provenance-status`.
- Same-minute identical quote observations deduplicated using a SHA-256 fingerprint.
- SQLite migration adds `observation_fingerprint` to existing tables without deleting rows.
- This does NOT establish independently verified Upstox quote timestamps or persistent hosting storage.
- Research-only, NO_TRADE, no automated paper entry or real orders.
