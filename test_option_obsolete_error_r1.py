import asyncio
import option_subscription as module


def test_obsolete_authorization_error_does_not_pollute_new_contract(monkeypatch):
    sub = module.OptionSubscription()
    sub.select('NSE_FO|old')
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN', 'test')
    monkeypatch.setattr(module, 'market_open', lambda: sub.key == 'NSE_FO|old')
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, *args, **kwargs):
            sub.select('NSE_FO|new')
            raise RuntimeError('obsolete request failed')
    async def stop(_):
        raise asyncio.CancelledError()
    monkeypatch.setattr(module.httpx, 'AsyncClient', Client)
    monkeypatch.setattr(module.asyncio, 'sleep', stop)
    try:
        asyncio.run(sub.run())
    except asyncio.CancelledError:
        pass
    assert sub.key == 'NSE_FO|new'
    assert sub.last_error is None
    assert sub.snapshot()['decision'] == 'NO_TRADE'
