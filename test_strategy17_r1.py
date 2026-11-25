import asyncio
from datetime import date
from strategy_mapping_batch_r1 import batch

def test_archive_gate():
    async def fetch(*a): raise AssertionError('unexpected fetch')
    r=asyncio.run(batch({},fetch,date(2026,11,17),0,1,40,.1,10))
    assert r['status']=='ARCHIVE_NOT_READY' and r['decision']=='NO_TRADE'

def test_mapping_route():
    from main import app
    assert '/api/strategy-mapping-batch-r1' in app.openapi()['paths']

def test_no_signals():
    async def fetch(*a): raise AssertionError('unexpected fetch')
    r=asyncio.run(batch({'status':'COMPLETE','comparison_result':{'historical_signal_events':[]}},fetch,date(2020,1,1),0,1,40,.1,10))
    assert r['status']=='NO_SIGNALS_IN_BATCH'
