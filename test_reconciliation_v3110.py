from datetime import datetime,timedelta,timezone
from history_reconciliation import compare_broker_timeframes
from mtf_engine import build_timeframes

def candles(n=30):
    start=datetime(2026,11,16,3,45,tzinfo=timezone.utc)
    return [{'timestamp':(start+timedelta(minutes=i)).isoformat(),'open':100+i,'high':101+i,'low':99+i,'close':100.5+i,'volume':1} for i in range(n)]

def test_identical():
    one=candles(); mtf=build_timeframes(one)['timeframes']
    result=compare_broker_timeframes(one,mtf['5']['candles'],mtf['15']['candles'])
    assert result['independently_reconciled'] is True
    assert result['signal_ready'] is False

def test_mismatch_rejected():
    one=candles();mtf=build_timeframes(one)['timeframes']
    five=[dict(x) for x in mtf['5']['candles']];five[0]['close']+=5
    result=compare_broker_timeframes(one,five,mtf['15']['candles'])
    assert result['status']=='ACTION_REQUIRED'
    assert result['timeframes']['5']['mismatch_count']==1

def test_missing_rejected():
    one=candles();mtf=build_timeframes(one)['timeframes']
    result=compare_broker_timeframes(one,mtf['5']['candles'][:-1],mtf['15']['candles'])
    assert result['independently_reconciled'] is False

def test_empty_rejected():
    result=compare_broker_timeframes([],[],[])
    assert result['independently_reconciled'] is False
