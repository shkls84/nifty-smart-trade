import asyncio
from types import SimpleNamespace
from strategy_prospective_r1 import Collector, inspect_observation

def test_rejection_reasons():
    c=SimpleNamespace(candidate_valid=lambda:False,is_open=lambda:False)
    assert inspect_observation({},c)[1]=='MARKET_CLOSED'
    c.is_open=lambda:True
    assert inspect_observation({},c)[1]=='CANDIDATE_INVALID_OR_STALE'
    c.candidate_valid=lambda:True; c.candidate_key='NSE_FO|1'
    assert inspect_observation({},c)[1]=='CONTRACT_MISMATCH'

def test_worker_diagnostics():
    async def run():
        c=Collector(); candidate=SimpleNamespace(candidate_valid=lambda:False,is_open=lambda:True,status='no_candidate',last_no_candidate_reason='DIRECTIONAL_CANDIDATE_MISSING')
        await c.step({},candidate)
        r=c.report(); assert r['collection_reason']=='CANDIDATE_INVALID_OR_STALE' and r['candidate_reason']=='DIRECTIONAL_CANDIDATE_MISSING' and r['last_attempt_utc'] and r['decision']=='NO_TRADE'
        c.start(lambda:{},candidate); await asyncio.sleep(.01)
        assert c.report()['worker_running']; await c.stop(); assert not c.report()['worker_running']
    asyncio.run(run())
