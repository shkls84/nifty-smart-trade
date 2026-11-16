import asyncio
import pytest
import upstox
from fastapi import HTTPException

@pytest.fixture(autouse=True)
def reset(monkeypatch):
    upstox._CACHE.clear(); upstox._INFLIGHT.clear()
    upstox._COOLDOWN_UNTIL = 0; upstox._NEXT_REQUEST_AT = 0
    for key in upstox._STATS: upstox._STATS[key] = 0
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN', 'fake-token')
    monkeypatch.setenv('NST_UPSTOX_MIN_REQUEST_SPACING_SECONDS', '0')

@pytest.mark.asyncio
async def test_shared_cache_across_consumers(monkeypatch):
    count=0
    async def fake_request(*args):
        nonlocal count
        count+=1
        await asyncio.sleep(.01)
        return {'status':'success','data':{'candles':[]}}
    monkeypatch.setattr(upstox, '_request', fake_request)
    path='/v3/historical-candle/intraday/NIFTY/minutes/1'
    await asyncio.gather(upstox.get_json(path),upstox.get_json(path),upstox.get_json(path))
    await upstox.get_json(path)
    assert count==1
    assert upstox.cache_diagnostics()['singleflight_joins']>=2
    assert upstox.cache_diagnostics()['cache_hits']>=1

@pytest.mark.asyncio
async def test_cooldown_rejects_uncached_request():
    upstox._COOLDOWN_UNTIL=upstox.time.monotonic()+30
    with pytest.raises(HTTPException) as exc:
        await upstox.get_json('/fresh')
    assert exc.value.detail['code']=='UPSTREAM_COOLDOWN'
    assert upstox.cache_diagnostics()['cooldown_remaining_seconds']>0

@pytest.mark.asyncio
async def test_expired_cache_never_served(monkeypatch):
    path='/fresh'; token='fake-token'; key=upstox._key(path,None,token)
    upstox._CACHE[key]=(upstox.time.monotonic()-1,{'old':True})
    async def fake_request(*args): return {'new':True}
    monkeypatch.setattr(upstox,'_request',fake_request)
    assert await upstox.get_json(path)=={'new':True}

@pytest.mark.asyncio
async def test_upstream_pacing(monkeypatch):
    monkeypatch.setenv('NST_UPSTOX_MIN_REQUEST_SPACING_SECONDS','0.03')
    start=upstox.time.monotonic()
    await asyncio.gather(upstox._pace_upstream(),upstox._pace_upstream())
    assert upstox.time.monotonic()-start>=0.025
    assert upstox._STATS['upstream_requests']==2

def test_ttl_limits(monkeypatch):
    monkeypatch.setenv('NST_CANDLE_CACHE_SECONDS','1000')
    monkeypatch.setattr(upstox, '_market_session_closed', lambda: False)
    assert upstox._ttl('/v3/historical-candle/intraday/x/minutes/1')==60
    assert upstox._ttl('/v3/historical-candle/x/minutes/1/2026-11-13/2026-11-13')==600

def test_diagnostics_safe():
    d=upstox.cache_diagnostics()
    assert d['decision']=='NO_TRADE' and d['signal_enabled'] is False
    assert 'token' not in str(d).lower()
