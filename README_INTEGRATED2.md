# NST integrated2 — development candidate, not trading certified

Adds `/api/option-quote-readiness`, a read-only diagnostic for the observed CE/PE candidate. It uses existing broker-chain quote validation and never authorizes a trade. Missing broker exchange quote timestamps or unverified timestamp provenance remain blocking. Missing candidate and broker errors return fail-closed diagnostics. No real order execution.

Local pytest suite passes; this does NOT establish live broker freshness, durable Supabase history, or end-to-end trading certification. Do not enable trade recommendations based solely on this diagnostic.
