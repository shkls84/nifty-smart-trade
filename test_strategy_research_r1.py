from datetime import datetime, timedelta, timezone
import pytest
from strategy_research_r1 import compare

def rows(n, minutes):
    t=datetime(2026,11,23,3,45,tzinfo=timezone.utc)
    return [dict(timestamp=(t+timedelta(minutes=i*minutes)).isoformat(),open=100+i,high=102+i,low=99+i,close=101+i) for i in range(n)]
def data():
    return {'timeframes':{'5':{'candles':rows(160,5)},'15':{'candles':rows(54,15)}}}
def test_no_trade_and_baseline():
    r=compare(data()); assert r['decision']=='NO_TRADE' and not r['strategy_validated']; assert r['comparison']['baseline']['observations']==10; assert r['comparison']['baseline']['correct']==10
    assert r['comparison']['indicator_filter']['observations']==0 # RSI 100

def test_no_future_15m():
    d=data(); d['timeframes']['15']['candles']=rows(49,15); assert compare(d)['comparison']['baseline']['observations']==0

def test_invalid_chronology():
    d=data(); d['timeframes']['5']['candles'][1]=d['timeframes']['5']['candles'][0];
    with pytest.raises(ValueError): compare(d)

def test_nan():
    d=data(); d['timeframes']['5']['candles'][0]['close']=float('nan')
    with pytest.raises(ValueError): compare(d)

def test_empty():
    assert compare({})['comparison']['baseline']['directional_hit_rate'] is None
