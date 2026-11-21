"""Offline regression: broker authorization must not subscribe a superseded contract."""
import asyncio
import option_subscription as module


def test_contract_switch_during_authorization_does_not_open_old_socket(monkeypatch):
    sub = module.OptionSubscription()
    sub.select('NSE_FO|old')
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN', 'offline-test-token')
    calls = {'sockets': 0, 'market': 0}

    def market_open():
        calls['market'] += 1
        return calls['market'] == 1

    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {'data': {'authorized_redirect_uri': 'wss://offline.example/ws'}}

    class Client:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def get(self, *args, **kwargs):
            sub.select('NSE_FO|new')
            return Response()

    def connect(*args, **kwargs):
        calls['sockets'] += 1
        raise AssertionError('stale authorization opened a socket')

    async def sleep(_):
        raise asyncio.CancelledError()

    monkeypatch.setattr(module, 'market_open', market_open)
    monkeypatch.setattr(module.httpx, 'AsyncClient', Client)
    monkeypatch.setattr(module.websockets, 'connect', connect)
    monkeypatch.setattr(module.asyncio, 'sleep', sleep)
    try:
        asyncio.run(sub.run())
    except asyncio.CancelledError:
        pass
    assert calls['sockets'] == 0
    assert sub.key == 'NSE_FO|new'
    assert sub.snapshot()['quote_verified'] is False


def test_selection_generation_invalidates_previous_observation():
    sub = module.OptionSubscription()
    sub.select('NSE_FO|one')
    old_generation = sub.generation
    sub.select('NSE_FO|two')
    assert sub.generation > old_generation
    assert sub.snapshot()['observed_top_book'] is None
    assert sub.snapshot()['decision'] == 'NO_TRADE'
