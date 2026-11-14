"""NIFTY Smart Trade v0.2.0 research dashboard. No trading endpoints."""
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from indicators import analyze
from upstox import get_json

app = FastAPI(title='NIFTY Smart Trade',version='0.2.0')
KEY = 'NSE_INDEX|Nifty 50'
IST = ZoneInfo('Asia/Kolkata')

@app.get('/',response_class=HTMLResponse)
def home():
    return Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')

@app.get('/health')
def health():
    return {'status':'ok','version':'0.2.0','project':'NIFTY Smart Trade',
            'mode':'research_only','token_configured':bool(os.getenv('UPSTOX_ACCESS_TOKEN','').strip()),
            'automatic_trading':False}

@app.get('/api/instruments/config')
def instrument_config():
    return {'nifty_instrument_key':os.getenv('NIFTY_INSTRUMENT_KEY',KEY)}

def parse_candles(data):
    result=[]
    for x in data.get('data',{}).get('candles',[]):
        if len(x)<5: continue
        o,h,l,c=map(float,x[1:5])
        if h < max(o,c) or l > min(o,c) or h <= 0 or l <= 0: continue
        result.append({'timestamp':x[0],'open':o,'high':h,'low':l,'close':c,
                       'volume':x[5] if len(x)>5 else None})
    result.sort(key=lambda x:x['timestamp'])
    return result

def completed_candles(candles, interval):
    now=datetime.now(timezone.utc)
    result=[]
    for candle in candles:
        try:
            ts=datetime.fromisoformat(candle['timestamp'].replace('Z','+00:00'))
            if ts.tzinfo is None: continue
            if ts.astimezone(timezone.utc)+timedelta(minutes=interval)<=now:
                result.append(candle)
        except (ValueError,TypeError):
            continue
    return result

async def fetch_candles(interval, trading_date=None):
    if interval not in (1,3,5,10,15,30):
        raise HTTPException(400,'Unsupported interval')
    key=os.getenv('NIFTY_INSTRUMENT_KEY',KEY)
    encoded=quote(key,safe='')
    if trading_date:
        # Upstox Historical Candle V3: /{instrument_key}/{unit}/{interval}/{to_date}/{from_date}
        d=trading_date.isoformat()
        path=f'/v3/historical-candle/{encoded}/minutes/{interval}/{d}/{d}'
    else:
        path=f'/v3/historical-candle/intraday/{encoded}/minutes/{interval}'
    payload=await get_json(path)
    return {'instrument_key':key,'interval':interval,'trading_date':str(trading_date) if trading_date else None,
            'candles':parse_candles(payload),'source':'historical' if trading_date else 'intraday'}

@app.get('/api/candles')
async def candles(interval:int=Query(5),trading_date:date|None=None):
    return await fetch_candles(interval,trading_date)

@app.get('/api/analysis')
async def analysis(interval:int=Query(5),trading_date:date|None=None):
    payload=await fetch_candles(interval,trading_date)
    bars=completed_candles(payload['candles'],interval)
    return {'interval_minutes':interval,'source':payload['source'],
            'last_candle_time':bars[-1]['timestamp'] if bars else None,
            **analyze(bars)}

@app.get('/api/overview')
async def overview(trading_date:date|None=None):
    out={}
    for interval in (5,15):
        payload=await fetch_candles(interval,trading_date)
        bars=completed_candles(payload['candles'],interval)
        out[str(interval)]={'candles':bars[-120:],'analysis':analyze(bars)}
    return {'mode':'research_only','decision':'NO_TRADE','trading_ready':False,
            'source':'historical' if trading_date else 'intraday',
            'trading_date':str(trading_date) if trading_date else None,'timeframes':out}

@app.get('/api/option-chain')
async def option_chain(expiry_date:date):
    return await get_json('/v2/option/chain',{
        'instrument_key':os.getenv('NIFTY_INSTRUMENT_KEY',KEY),
        'expiry_date':expiry_date.isoformat()})
