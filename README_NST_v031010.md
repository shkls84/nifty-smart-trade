# NST v0.3.10.10 — Independent Broker Candle Reconciliation

Adds GET /api/historical-reconciliation?trading_date=YYYY-MM-DD. Compares Upstox 1m-derived 5m/15m OHLC against separately fetched Upstox 5m and 15m bars. Time buckets use NSE 09:15 IST alignment. A mismatch, missing data or upstream error fails closed. Historical data is NOT recovered by this diagnostic; 2026-11-10 remains unresolved until actual source candles are obtained or a verified market closure is established. Broker-to-broker independent source verification is NOT achieved. NO_TRADE remains enforced.
