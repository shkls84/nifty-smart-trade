import asyncio
from datetime import date
from strategy_archive_r1 import Archive,load,save
from test_strategy_history_r1 import bars

def test_storage(tmp_path):
    p=str(tmp_path/'a.db'); d=date(2026,11,23)
    save(p,'a',d,{'1':[]}); save(p,'a',d,{'1':[1]})
    assert load(p,'a',d)=={'1':[1]} and load(p,'b',d) is None

def test_archive(tmp_path):
    async def go():
        a=Archive(); d=date(2026,11,23); calls=[]
        async def fetch(n,day):
            calls.append(n); return {'instrument_key':'a','candles':bars(day,n)}
        # Use a completed date relative to actual runtime.
        d=date(2026,6,15)
        p=str(tmp_path/'a.db'); a.start([d],fetch,'a',p); await a.task
        assert a.snapshot()['status']=='COMPLETE',a.snapshot()
        assert a.snapshot()['accepted_sessions']==1 and a.snapshot()['decision']=='NO_TRADE'
        a.start([d],fetch,'a',p); await a.task
        assert len(calls)==3
    asyncio.run(go())
