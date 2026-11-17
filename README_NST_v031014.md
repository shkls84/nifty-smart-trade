# NST v0.3.10.14 — V2 interval compatibility correction

Official Upstox V2 historical candle documentation accepts 1minute, 30minute, day, week, month, **not** 5minute or 15minute. V3 supports custom 5m and 15m intervals.

This update avoids invalid V2 fallback calls for 5m and 15m and returns `fallback_status: NOT_SUPPORTED_FOR_INTERVAL` when V3 returns zero candles. 1m fallback remains unchanged. No synthetic candles or trading enablement.

**Limitations:** Upstox live API and 2026-11-10 historical recovery not verified. `NO_TRADE` remains enforced. Upload all source files at repository root; do not upload an enclosing folder.

Sources: https://upstox.com/developer/api-documentation/get-historical-candle-data/ and https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/
