import pytest
from strategy_risk_r1 import replay,status

def q(s,b,a,key='NSE_FO|123'):
    return dict(timestamp=f'2026-11-25T04:00:{s:02d}+00:00',bid=b,ask=a,instrument_key=key)

def test_replay_stop_first():
    r=replay([q(0,99,100),q(1,94,95),q(2,120,121)],10,2)
    assert len(r['results'])==12
    assert r['results'][0]['reason']=='STOP'
    assert r['results'][0]['net_pnl']==-62
    assert r['results'][-1]['reason']=='TARGET'
    assert not r['validated']

def test_replay_costs():
    r=replay([q(0,99,100),q(1,110,111)],10,5,1)
    assert r['results'][0]['net_pnl']==75

@pytest.mark.parametrize('rows',[[q(0,99,100),q(0,100,101)],[q(0,99,100),q(1,102,101)],[q(0,99,100),q(1,100,101,'NSE_FO|456')]])
def test_reject(rows):
    with pytest.raises(ValueError): replay(rows,10,0)

def test_safety():
    assert status()['decision']=='NO_TRADE' and not status()['signal_ready']
