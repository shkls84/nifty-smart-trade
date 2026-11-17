import asyncio
from unittest.mock import patch
from history_sources import legacy_path, fetch_with_legacy

def test_legacy_path():
    assert legacy_path('NSE_INDEX|Nifty 50',1,'2026-11-10') == '/v2/historical-candle/NSE_INDEX%7CNifty%2050/1minute/2026-11-10/2026-11-10'

def test_no_fallback_if_primary_has_bars():
    p={'candles':[{'timestamp':'x'}]}
    async def forbidden(*args): raise AssertionError('unexpected fallback')
    with patch('history_sources.get_json',forbidden):
        out=asyncio.run(fetch_with_legacy('key',1,'2026-11-10',lambda x:x,p))
    assert out['fallback_attempted'] is False

def test_fallback_success():
    async def get(*args): return {'data':{'candles':[1]}}
    with patch('history_sources.get_json',get):
        out=asyncio.run(fetch_with_legacy('key',1,'2026-11-10',lambda x:x['data']['candles'],{'candles':[]}))
    assert out['source']=='upstox_v2_historical' and out['candles']==[1]

def test_empty_fallback_fails_closed():
    async def get(*args): return {'data':{'candles':[]}}
    with patch('history_sources.get_json',get):
        out=asyncio.run(fetch_with_legacy('key',1,'2026-11-10',lambda x:x['data']['candles'],{'candles':[]}))
    assert out['candles']==[] and out['fallback_status']=='EMPTY'

def test_error_fallback_fails_closed():
    async def get(*args): raise RuntimeError('secret')
    with patch('history_sources.get_json',get):
        out=asyncio.run(fetch_with_legacy('key',1,'2026-11-10',lambda x:x,{'candles':[]}))
    assert out['fallback_status']=='UNAVAILABLE' and 'secret' not in str(out)
