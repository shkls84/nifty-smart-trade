# NST v0.3.10.5 — Quote Observation Journal

- Adds POST `/api/paper/observe-quote?option_type=CE&strike=25300&expiry=YYYY-MM-DD` to retrieve an option-chain snapshot and record a **read-only** diagnostic observation.
- Adds GET `/api/paper/quote-observations?limit=50` to inspect recorded observations.
- Never labels broker REST receipt time as an exchange quote timestamp. All snapshots remain `quote_verified=false` and **cannot** initiate simulated entries or real orders.
- SQLite uses `NST_PAPER_DB_PATH`; durability requires a persistent disk configured in the deployment environment, not merely an environment variable.
- Existing manual journal and dashboard unchanged. Research only, NO_TRADE.
- Remaining: independently verified exchange timestamp, durable storage deployment validation, verified live premium tracking and automated paper fills.
