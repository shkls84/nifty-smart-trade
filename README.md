# NIFTY Smart Trade — Phase 1 starter (v0.1.0)

Research-only read-only Upstox API backend. **Not ready for real-money trading.** No order placement APIs, no automatic trading, no CE/PE recommendation yet.

## Included
- FastAPI with `/health`, `/docs`, `/api/candles`, `/api/analysis`, `/api/option-chain`
- Upstox read-only REST calls; bearer token is server-side only
- EMA 9/21/50, RSI 14, MACD line (not full MACD signal), basic candlestick shapes
- Conservative `NO_TRADE` until proper validation
- Basic offline unit tests

## Local start
```bash
python -m pip install -r requirements.txt
export UPSTOX_ACCESS_TOKEN='YOUR_SECRET_TOKEN'
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
Visit `/health` and `/docs`. Never share your token.

## Render deployment
1. Render > New > Web Service > Connect `shkls84/nifty-smart-trade`.
2. Runtime: Python; Build Command: `pip install -r requirements.txt`.
3. Start Command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`.
4. Environment: `UPSTOX_ACCESS_TOKEN` = analytics token (secret); optional `NIFTY_INSTRUMENT_KEY`.
5. Deploy and check `/health` then `/docs`. Do not post screenshots showing secrets.

## Important limitations
- REST intraday candle data is not a live WebSocket stream. Upstox API access, limits and data availability must be verified.
- `/api/analysis` drops the last candle to avoid using unfinished bars; this may discard a valid completed candle.
- No live signal/strike/entry/SL/target or demo P&L logic yet.
- `/api/option-chain` is raw API data for diagnostics, not a trade recommendation.
- Option-chain availability depends on Upstox permissions, valid NIFTY instrument key and expiry.
- MACD line is preliminary, not complete MACD signal and histogram.
- Public deployment should add authentication and rate limits before exposing raw data endpoints widely.
- Upstox Analytics Token must stay in Render secrets, not in repository or client/browser.

## Next milestones
1. Verify live Upstox market data and correct instrument/expiry.
2. Implement candle close timestamps, historical data, WebSocket and full indicators.
3. Validate option premium, liquidity, IV, OI and Greeks; signal engine and risk rules.
4. PWA dashboard, paper trading, storage, backtests and forward validation.
