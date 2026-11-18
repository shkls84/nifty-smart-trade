# NST 0.4.0-integrated3 — diagnostic and persistence readback candidate

- `/api/option-quote-readiness` now reports a safe failing stage (`candidate_observation`, `candidate_selection`, `option_chain_fetch`, `quote_validation`), HTTP status, recognized upstream error code, and bounded upstream HTTP status/retry seconds. It never returns raw exception details or credentials.
- Added read-only Supabase historical candle readback helper `verify_existing`; exact count, SHA-256 and candle payload must match. This is not an automatic history certification or proof of deployed Supabase configuration.
- Version identifiers updated; 130 local tests passed.
- Remains research-only and fail-closed (`NO_TRADE`). Quote provenance and end-to-end signal certification are NOT complete. No order execution.
- Next live test after deployment: `/api/option-quote-readiness` and `/api/signal-readiness-audit`; never share secrets or API tokens.
