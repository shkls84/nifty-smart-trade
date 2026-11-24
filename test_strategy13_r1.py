import asyncio
from datetime import datetime, timezone, date
from types import SimpleNamespace
from strategy_prospective_r1 import observation, expired_probe, Collector

def test_observation():
    now=datetime.now(timezone.utc); key='NSE_FO|123'
    c=SimpleNamespace(candidate_valid=lambda:True,candidate_key=key,candidate_expiry=date.today(),last_observation={'candidate_side':'PE'})
    s=dict(instrument_key=key,depth_safe_to_display=True,depth_current_generation_matches=True,observed_top_book=dict(instrument_key=key,bid=10,ask=11),websocket_receipt_at_utc=now.isoformat())
    assert observation(s,c,now)['exchange_timestamp_verified'] is False
    s['depth_current_generation_matches']=False
    assert observation(s,c,now) is None

def test_probe():
    async def fetch(path,params=None):
        if params: return {'data':[{'instrument_key':'NSE_FO|123|2025-01-01'}]}
        return {'data':{'candles':[[1,2,3]]}}
    r=asyncio.run(expired_probe(fetch,date(2025,1,1),date(2025,1,1)))
    assert r['status']=='CANDLES_RETURNED' and not r['quote_replay_eligible']

def test_safety():
    r=Collector().report(); assert r['decision']=='NO_TRADE' and not r['signal_ready']
