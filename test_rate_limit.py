import asyncio
import httpx
import pytest
from fastapi import HTTPException
import upstox

@pytest.fixture(autouse=True)
def clean(monkeypatch):
    upstox._CACHE.clear(); upstox._INFLIGHT.clear(); upstox._COOLDOWN_UNTIL = 0
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN', 'test-token-not-real')

@pytest.mark.asyncio
async def test_cache_and_singleflight(monkeypatch):
    count = 0
    async def fake_request(path, params, token):
        nonlocal count
        count += 1
        await asyncio.sleep(.02)
        return {'status':'success','data':{'candles':[]}}
    monkeypatch.setattr(upstox, '_request', fake_request)
    a,b,c = await asyncio.gather(*(upstox.get_json('/v3/historical-candle/intraday/a/minutes/1') for _ in range(3)))
    assert count == 1 and a == b == c
    await upstox.get_json('/v3/historical-candle/intraday/a/minutes/1')
    assert count == 1

@pytest.mark.asyncio
async def test_429_cooldown(monkeypatch):
    calls = 0
    class Client:
        async def __aenter__(self):return self
        async def __aexit__(self,*a):pass
        async def get(self,*a,**k):
            nonlocal calls
            calls += 1
            return httpx.Response(429, headers={'Retry-After':'30'}, request=httpx.Request('GET','https://api.upstox.com/a'))
    monkeypatch.setattr(upstox.httpx,'AsyncClient',lambda **kwargs:Client())
    with pytest.raises(HTTPException) as e:
        await upstox.get_json('/v3/historical-candle/intraday/a/minutes/1')
    assert e.value.status_code == 503 and e.value.detail['code'] == 'UPSTREAM_RATE_LIMIT'
    with pytest.raises(HTTPException) as e:
        await upstox.get_json('/v3/historical-candle/intraday/a/minutes/1')
    assert e.value.detail['code'] == 'UPSTREAM_COOLDOWN' and calls == 1

@pytest.mark.asyncio
async def test_no_token(monkeypatch):
    monkeypatch.delenv('UPSTOX_ACCESS_TOKEN')
    with pytest.raises(HTTPException) as e:
        await upstox.get_json('/a')
    assert e.value.status_code == 503
