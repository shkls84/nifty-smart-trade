import pytest
import strategy_bulk_r1 as b
E=dict(timestamp='2026-11-16T04:45:00+00:00',side='CE',spot=25302,rule='a')
A=dict(status='COMPLETE',comparison_result=dict(historical_signal_events=[E,dict(E,rule='b')]))
class Memory:
    def __init__(self):self.states={}
    async def load(self,key):return self.states.get(key)
    async def save(self,key,state):self.states[key]=state

def test_dedup():
    assert b.opportunities(A['comparison_result']['historical_signal_events'])[0]['rules']==['a','b']

@pytest.mark.asyncio
async def test_resume(monkeypatch):
    store=Memory(); calls=[]
    async def fetch(path,params):return {'data':['2026-11-17']}
    async def batch(*args):
        calls.append(args);return dict(status='BATCH_RETURNED',durable_premium_archive=True,results=[dict(status='SCENARIO_COMPLETE',moneyness='ATM',results=[dict(net_pnl=10)]*3)])
    monkeypatch.setattr(b,'batch',batch)
    r=await b.run(A,fetch,store,50,1,20,True,b.digest(A['comparison_result']['historical_signal_events']))
    assert r['processed']==1 and r['total_events']==2 and r['status']=='COMPLETE'
    r=await b.run(A,fetch,store,50,1,20,True,b.digest(A['comparison_result']['historical_signal_events']))
    assert len(calls)==1 and r['metrics']['ATM_T1']['net_pnl']==10 and not r['signal_ready']

@pytest.mark.asyncio
async def test_failure_no_advance(monkeypatch):
    store=Memory()
    async def fetch(*args):return {'data':['2026-11-17']}
    async def batch(*args):return dict(status='CONTRACT_FETCH_FAILED')
    monkeypatch.setattr(b,'batch',batch)
    r=await b.run(A,fetch,store,50,1,20,True,b.digest(A['comparison_result']['historical_signal_events']))
    assert r['status']=='RETRY_REQUIRED' and all(not v['records'] for v in store.states.values())
