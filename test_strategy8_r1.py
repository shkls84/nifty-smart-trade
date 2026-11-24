import asyncio
from datetime import date
from unittest.mock import patch
from strategy_archive_r1 import Archive
from test_strategy_history_r1 import bars

class Remote:
    data={}
    def __init__(self,settings): pass
    async def load(self,k,d): return self.data.get((k,d))
    async def save(self,k,d,r): self.data[k,d]=r

def test_restart_remote():
    async def go():
        Remote.data.clear(); calls=[]; d=date(2026,6,15)
        async def fetch(n,day):
            calls.append(n); return {'instrument_key':'a','candles':bars(day,n)}
        with patch('strategy_archive_r1.config',return_value=('url','key')),patch('strategy_archive_r1.RemoteArchive',Remote):
            for i in range(2):
                a=Archive(); a.start([d],fetch,'a','unused'); await a.task
                assert a.state['status']=='COMPLETE',a.state
                assert a.state['durable_readback_sessions']==1
                assert a.state['resumed_sessions']==i
            assert len(calls)==3
    asyncio.run(go())

def test_remote_failure_no_fallback():
    class Broken(Remote):
        async def load(self,k,d): raise RuntimeError('secret')
    async def go():
        async def fetch(*a): raise AssertionError('must not fetch')
        with patch('strategy_archive_r1.config',return_value=('url','key')),patch('strategy_archive_r1.RemoteArchive',Broken):
            a=Archive(); a.start([date(2026,6,15)],fetch,'a','unused'); await a.task
            assert a.state['status']=='FAILED' and a.state['accepted_sessions']==0
            assert 'secret' not in str(a.snapshot())
    asyncio.run(go())

def test_remote_http_roundtrip():
    import httpx
    from strategy_durable_r1 import RemoteArchive
    from supabase_history import digest
    original=httpx.AsyncClient; saved=[]
    def handler(req):
        import json
        if req.method=='POST':
            saved[:]=json.loads(req.content); return httpx.Response(201)
        return httpx.Response(200,json=saved)
    async def go():
        with patch('strategy_durable_r1.httpx.AsyncClient',side_effect=lambda **kw:original(transport=httpx.MockTransport(handler),**kw)):
            r=RemoteArchive(('https://example.supabase.co','fake')); d=date(2026,6,15); p={'1':[1],'5':[2],'15':[3]}
            assert await r.load('a',d) is None
            await r.save('a',d,p); assert await r.load('a',d)==p
            saved[0]['sha256']='bad'
            import pytest
            with pytest.raises(ValueError): await r.load('a',d)
    asyncio.run(go())
