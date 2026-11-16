# NST v0.3.10.6 — Quote Timestamp Quality (fail closed)

Adds parsing of explicit `market_data.quote_timestamp` if supplied, ISO 8601 timezone-aware / epoch seconds / milliseconds; rejects missing, malformed, future, >60s old, and outside NSE session timestamps. A last-trade timestamp is NOT treated as a bid/ask quote timestamp. Because Upstox REST field provenance has not been independently established, **all quotes remain unverified and unusable for trading**, even with plausible timestamps. This is a diagnostic foundation, not a completed verified quote engine.

No autonomous paper entries, no live orders. Existing dashboard unchanged. SQLite observations retain explicit timestamp when available. Restart durability depends on configured persistent disk.
