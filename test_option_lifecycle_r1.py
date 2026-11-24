import asyncio
import option_subscription as m
import pytest

@pytest.mark.parametrize('mode', ['timeout','switch_timeout','switch_frame','close_frame'])
def test_receive_boundary(monkeypatch, mode):
    s=m.OptionSubscription(); s.select('NSE_FO|old'); opened=True
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN','test')
    monkeypatch.setattr(m,'market_open',lambda: opened and s.key=='NSE_FO|old')
    class Client:
        def __init__(self,**kw): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*a): pass
        async def get(self,*a,**kw): return self
        def raise_for_status(self): pass
        def json(self): return {'data':{'authorized_redirect_uri':'wss://test.invalid'}}
    class Socket:
        async def __aenter__(self): return self
        async def __aexit__(self,*a):
            if mode.startswith('switch'):
                assert s.last_error is None and s.status=='candidate_selected'
                assert s.recovery_count==0
            else:
                assert not s.production_guard.subscribed and s.last_depth is None
                assert s.status=='disconnected'
        async def send(self,*a): pass
        async def recv(self):
            nonlocal opened
            s.last_depth={'bid':1,'ask':2}
            if mode.startswith('switch'): s.select('NSE_FO|new')
            if mode=='close_frame': opened=False
            if mode.endswith('timeout'): raise asyncio.TimeoutError()
            return b'frame'
    async def wait(coro,timeout): return await coro
    async def stop(_): raise asyncio.CancelledError()
    monkeypatch.setattr(m.httpx,'AsyncClient',Client)
    monkeypatch.setattr(m.websockets,'connect',lambda *a,**kw: Socket())
    monkeypatch.setattr(m.asyncio,'wait_for',wait)
    monkeypatch.setattr(m.asyncio,'sleep',stop)
    monkeypatch.setattr(s,'observe_frame',lambda *a,**kw: pytest.fail('obsolete or closed frame consumed'))
    with pytest.raises(asyncio.CancelledError): asyncio.run(s.run())
    assert s.snapshot()['decision']=='NO_TRADE'
    assert s.last_depth is None
    assert s.snapshot()['recovery_build']=='R1-20261124-consolidated1'
    if mode=='timeout': assert s.last_recovery_reason=='WebSocketReceiveTimeout'
    if mode=='close_frame': assert s.last_recovery_reason=='MarketClosed'

def test_stop_clears_before_task_finishes():
    async def scenario():
        s=m.OptionSubscription(); s.select('NSE_FO|old'); s.status='connected'
        s.production_guard.subscribe(s.key,s.generation); s.last_depth={'bid':1,'ask':2}
        s.task=asyncio.create_task(asyncio.sleep(100))
        await s.stop()
        assert s.task is None and s.last_depth is None and not s.production_guard.subscribed
        assert s.last_recovery_reason=='WorkerStopped'
    asyncio.run(scenario())
