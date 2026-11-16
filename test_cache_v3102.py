"""Cache TTL and diagnostics regression tests; no live Upstox calls."""
import asyncio
from datetime import datetime, timezone
import pytest
import upstox

@pytest.fixture(autouse=True)
def reset(monkeypatch):
    upstox._CACHE.clear(); upstox._INFLIGHT.clear()
    upstox._COOLDOWN_UNTIL = 0
    for k in upstox._STATS: upstox._STATS[k] = 0
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN', 'test-token')
    monkeypatch.setenv('NST_UPSTOX_MIN_REQUEST_SPACING_SECONDS', '0')


def test_session_aware_ttl(monkeypatch):
    path = '/v3/historical-candle/intraday/x/minutes/1'
    monkeypatch.setattr(upstox, '_market_session_closed', lambda: False)
    assert upstox._ttl(path) == 30
    monkeypatch.setattr(upstox, '_market_session_closed', lambda: True)
    assert upstox._ttl(path) == 900


def test_ist_session_boundaries():
    assert not upstox._market_session_closed(datetime(2026,11,16,5,0,tzinfo=timezone.utc))
    assert upstox._market_session_closed(datetime(2026,11,16,10,10,tzinfo=timezone.utc))
    assert upstox._market_session_closed(datetime(2026,11,15,5,0,tzinfo=timezone.utc))

@pytest.mark.asyncio
async def test_same_key_reuse_and_ttl_diagnostics(monkeypatch):
    calls = 0
    async def fake_request(*args):
        nonlocal calls
        calls += 1
        return {'status':'success','data':{'candles':[]}}
    monkeypatch.setattr(upstox, '_request', fake_request)
    monkeypatch.setattr(upstox, '_market_session_closed', lambda: True)
    path='/v3/historical-candle/intraday/NIFTY/minutes/1'
    assert await upstox.get_json(path) == await upstox.get_json(path)
    d=upstox.cache_diagnostics()
    assert calls == 1 and d['cache_hits']==1 and d['cache_misses']==1
    assert d['intraday_cache_ttl_seconds']==900
    assert len(d['cache_entry_ttl_remaining_seconds'])==1
    assert 0 < d['cache_entry_ttl_remaining_seconds'][0] <= 900

@pytest.mark.asyncio
async def test_expired_entry_tracked(monkeypatch):
    path='/v3/historical-candle/intraday/NIFTY/minutes/1'
    key=upstox._key(path,None,'test-token')
    upstox._CACHE[key]=(upstox.time.monotonic()-1, {'old':True})
    async def fake_request(*args): return {'new':True}
    monkeypatch.setattr(upstox, '_request', fake_request)
    assert await upstox.get_json(path)=={'new':True}
    assert upstox.cache_diagnostics()['expired_entries']==1
