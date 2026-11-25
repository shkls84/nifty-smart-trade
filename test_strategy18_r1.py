import asyncio
from datetime import date
from strategy_mapping_batch_r1 import inventory,batch
A={'status':'COMPLETE','comparison_result':{'historical_signal_events':[{'timestamp':'2020-01-01T04:00:00+00:00','side':'CE','spot':100,'rule':'test'}]}}
def test_inventory():
    assert inventory(A)['signal_dates']=={'2020-01-01':1}
def test_separate_day():
    async def fetch(path,params=None):
        assert params['expiry_date']=='2020-01-02'
        return {'data':[]}
    r=asyncio.run(batch(A,fetch,date(2020,1,2),0,1,0,0,20,date(2020,1,1)))
    assert r['total_signals']==1 and r['results'][0]['status']=='NO_CONTRACT'
def test_empty_reason():
    async def fetch(*a): raise AssertionError()
    r=asyncio.run(batch(A,fetch,date(2020,1,2),0,1,0,0,20))
    assert r['empty_reason']=='NO_SIGNALS_ON_DATE' and r['archive_signal_count']==1
