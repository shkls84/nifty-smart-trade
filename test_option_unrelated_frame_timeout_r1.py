"""Selected contract liveness must not be certified by unrelated frames."""
import asyncio
import json
import option_subscription as module

KEY = 'NSE_FO|64489'

def test_unrelated_frames_do_not_reset_receive_timeout_budget(monkeypatch):
    sub = module.OptionSubscription()
    sub.select(KEY)
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN', 'test-token')
    calls = {'recv': 0}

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
            calls['recv'] += 1
            if calls['recv'] in (2, 4):
                return b'\x00'  # unrelated or empty protobuf frame
            raise asyncio.TimeoutError()
    async def fake_wait_for(coro, timeout): return await coro
    async def fake_sleep(_): raise asyncio.CancelledError()
    monkeypatch.setattr(module, 'market_open', lambda: True)
    monkeypatch.setattr(module.httpx, 'AsyncClient', Client)
    monkeypatch.setattr(module.websockets, 'connect', lambda *a, **kw: Socket())
    monkeypatch.setattr(module.asyncio, 'wait_for', fake_wait_for)
    monkeypatch.setattr(module.asyncio, 'sleep', fake_sleep)
    try: asyncio.run(sub.run())
    except asyncio.CancelledError: pass
    assert calls['recv'] == 5
    assert sub.last_error == 'WebSocketReceiveTimeout'
    assert sub.snapshot()['quote_verified'] is False
    assert sub.snapshot()['decision'] == 'NO_TRADE'
