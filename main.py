"""NIFTY Smart Trade Phase 1 research API: NO order endpoints."""
import os
from datetime import date
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from backend.indicators import analyze
from backend.upstox import get_json

app = FastAPI(title='NIFTY Smart Trade', version='0.1.0')

@app.get('/', response_class=HTMLResponse)
def home():
    return '''<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>NIFTY Smart Trade</title><style>body{font-family:system-ui;background:#101820;color:#f3f5f7;padding:25px;max-width:700px;margin:auto}a{color:#e5bb54}article{padding:18px;border:1px solid #48515a;border-radius:12px}</style></head><body><h1>NIFTY Smart Trade</h1><article><h2>Phase 1 · Research-only</h2><p>Manual trading project. No real orders or validated trade signals.</p><p><a href="/docs">Interactive API documentation</a> · <a href="/health">Health check</a></p></article></body></html>'''

@app.get('/health')
def health():
    return {'status': 'ok', 'version': '0.1.0', 'mode': 'research_only',
            'token_configured': bool(os.getenv('UPSTOX_ACCESS_TOKEN', '').strip())}

@app.get('/api/instruments/config')
def instrument_config():
    return {'nifty_instrument_key': os.getenv('NIFTY_INSTRUMENT_KEY', 'NSE_INDEX|Nifty 50'),
            'note': 'Verify instrument key against Upstox instruments master before use.'}

@app.get('/api/candles')
async def candles(unit: str = Query('minutes', pattern='^(minutes|hours|days)$'),
                  interval: int = Query(5, ge=1, le=300),
                  ):
    if unit == 'minutes' and interval not in (1, 3, 5, 10, 15, 30):
        raise HTTPException(400, 'Unsupported minute interval for this starter')
    if unit == 'hours' and interval != 1:
        raise HTTPException(400, 'Use 1-hour interval')
    if unit == 'days' and interval != 1:
        raise HTTPException(400, 'Use 1-day interval')
    key = os.getenv('NIFTY_INSTRUMENT_KEY', 'NSE_INDEX|Nifty 50')
    # Upstox V3 intraday candle API: instrument_key/unit/interval
    from urllib.parse import quote
    path = f'/v3/historical-candle/intraday/{quote(key, safe="")}/{unit}/{interval}'
    data = await get_json(path)
    raw = data.get('data', {}).get('candles', [])
    parsed = [{'timestamp': x[0], 'open': x[1], 'high': x[2], 'low': x[3],
               'close': x[4], 'volume': x[5] if len(x) > 5 else None} for x in raw]
    parsed.sort(key=lambda x: x['timestamp'])
    return {'instrument_key': key, 'unit': unit, 'interval': interval,
            'candles': parsed, 'note': 'Upstox intraday feed may include an unfinished candle; do not treat last candle as closed.'}

@app.get('/api/analysis')
async def analysis(interval: int = Query(5, ge=1, le=15)):
    if interval not in (5, 15):
        raise HTTPException(400, 'Only 5m and 15m analysis supported')
    payload = await candles(unit='minutes', interval=interval)
    # Conservative: drop most recent candle because it may still be forming.
    completed = payload['candles'][:-1]
    return {'interval_minutes': interval, 'data_note': 'Most recent candle excluded conservatively; may omit a completed candle.',
            **analyze(completed)}

@app.get('/api/option-chain')
async def option_chain(expiry_date: date):
    key = os.getenv('NIFTY_INSTRUMENT_KEY', 'NSE_INDEX|Nifty 50')
    return await get_json('/v2/option/chain', {'instrument_key': key, 'expiry_date': expiry_date.isoformat()})
