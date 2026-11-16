# NST v0.3.10.4 — Read-only option quote diagnostics

## New endpoint
GET /api/paper/verified-quote?option_type=CE&strike=25000&expiry=YYYY-MM-DD

Returns observed option chain bid/ask, spread, volume, OI and rejection reasons.
**Important:** REST receipt time is not an independently verified exchange quote timestamp.
The endpoint therefore intentionally returns `quote_verified=false`, `quote_usable=false`, and `NO_TRADE` until a trusted timestamp source and freshness tests are integrated.

## Paper journal storage
Set `NST_PAPER_DB_PATH=/var/data/nst_paper.sqlite3` only if a persistent disk is mounted at `/var/data` in Render. Merely setting the environment variable does NOT provision durable storage. The status response explicitly reports `durable_storage_verified=false` until independently verified.

No auto-entry, auto-exit, live broker orders or signal activation is added. Existing dashboard remains unchanged.
