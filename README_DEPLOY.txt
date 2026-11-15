NIFTY Smart Trade backend v0.2.9

Upload these 6 application files to GitHub repository ROOT (not a subfolder): main.py, dashboard.html, live_quotes.py, upstox_stream.py, tick_candles.py, requirements.txt. Keep existing indicators.py and upstox.py unchanged.

New API: https://nifty-smart-trade.onrender.com/api/live-candles
Verify version: https://nifty-smart-trade.onrender.com/health
WebSocket status: https://nifty-smart-trade.onrender.com/api/stream-status

Existing dashboard HTML is unchanged, so UI label remains v0.2.8. This update adds backend sampled-tick candles only; it does not implement trading signals. No trading on these candles.
