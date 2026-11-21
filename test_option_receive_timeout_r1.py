"""Offline tests: silent WebSocket must reconnect and must never certify stale depth."""
import asyncio
import json
import option_subscription as module

KEY = 'NSE_FO|64489'


def test_three_receive_timeouts_force_reconnect(monkeypatch):
    sub = module.OptionSubscription()
    sub.select(KEY)
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN', 'test-token')
    calls = {'authorizations': 0, 'receives': 0, 'connections': 0}

    class Response:
        def raise_for_status(self): pass
        def json(self): return {'data': {'authorized_redirect_uri': 'wss://test.invalid/ws'}}

    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, *args, **kwargs):
            calls['authorizations'] += 1
            return Response()

    class Socket:
        async def __aenter__(self):
            calls['connections'] += 1
            return self
        async def __aexit__(self, *args): pass
        async def send(self, payload):
            assert json.loads(payload)['data']['instrumentKeys'] == [KEY]
        async def recv(self):
            calls['receives'] += 1
            raise asyncio.TimeoutError()

    async def fake_wait_for(coro, timeout):
        return await coro

    async def fake_sleep(_):
        assert calls['receives'] == 3
        assert sub.snapshot()['quote_verified'] is False
        assert sub.snapshot()['observed_top_book'] is None
        raise asyncio.CancelledError()

    monkeypatch.setattr(module, 'market_open', lambda: True)
    monkeypatch.setattr(module.httpx, 'AsyncClient', Client)
    monkeypatch.setattr(module.websockets, 'connect', lambda *a, **kw: Socket())
    monkeypatch.setattr(module.asyncio, 'wait_for', fake_wait_for)
    monkeypatch.setattr(module.asyncio, 'sleep', fake_sleep)
    try:
        asyncio.run(sub.run())
    except asyncio.CancelledError:
        pass
    assert calls == {'authorizations': 1, 'receives': 3, 'connections': 1}
    assert sub.status == 'disconnected'
    assert sub.last_error == 'WebSocketReceiveTimeout'
    assert sub.snapshot()['decision'] == 'NO_TRADE'


def test_selection_generation_change_does_not_get_old_socket_status():
    sub = module.OptionSubscription()
    sub.select(KEY)
    old = sub.generation
    sub.select('NSE_FO|other')
    assert sub.generation != old
    assert sub.status == 'candidate_selected'
    assert sub.snapshot()['observed_top_book'] is None
