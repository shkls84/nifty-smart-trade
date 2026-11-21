"""Unrelated traffic cannot indefinitely postpone selected-option reconnection."""
import asyncio
import json
import option_subscription as module

KEY = 'NSE_FO|64489'

def test_continuous_unrelated_frames_trigger_selected_contract_deadline(monkeypatch):
    sub = module.OptionSubscription()
    sub.select(KEY)
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN', 'test-token')
    ticks = {'time': 0.0, 'recv': 0}

    class Response:
        def raise_for_status(self): pass
        def json(self): return {'data': {'authorized_redirect_uri': 'wss://test.invalid/ws'}}
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, *args, **kwargs): return Response()
    class Socket:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def send(self, payload):
            assert json.loads(payload)['data']['instrumentKeys'] == [KEY]
        async def recv(self):
            ticks['recv'] += 1
            ticks['time'] += 4
            return b'\x00'  # unrelated/empty frame, but socket never times out
    async def fake_wait_for(coro, timeout): return await coro
    async def fake_sleep(_): raise asyncio.CancelledError()
    monkeypatch.setattr(module, 'market_open', lambda: True)
    monkeypatch.setattr(module.time, 'monotonic', lambda: ticks['time'])
    monkeypatch.setattr(module.httpx, 'AsyncClient', Client)
    monkeypatch.setattr(module.websockets, 'connect', lambda *a, **kw: Socket())
    monkeypatch.setattr(module.asyncio, 'wait_for', fake_wait_for)
    monkeypatch.setattr(module.asyncio, 'sleep', fake_sleep)
    try: asyncio.run(sub.run())
    except asyncio.CancelledError: pass
    assert ticks['recv'] == 8
    assert sub.last_error == 'SelectedContractFeedTimeout'
    assert sub.snapshot()['quote_verified'] is False
    assert sub.snapshot()['decision'] == 'NO_TRADE'
