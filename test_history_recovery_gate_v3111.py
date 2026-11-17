from datetime import date, datetime, timedelta, timezone
from mtf_engine import build_timeframes
from history_recovery_gate import inspect_day

def sample(n=375):
    start=datetime(2026,11,10,3,45,tzinfo=timezone.utc)
    return [{'timestamp':(start+timedelta(minutes=i)).isoformat(),'open':100+i/10,'high':101+i/10,'low':99+i/10,'close':100.5+i/10,'volume':1} for i in range(n)]

def test_complete_and_matching_still_no_trade():
    one=sample(); m=build_timeframes(one)['timeframes']
    r=inspect_day(date(2026,11,10),one,m['5']['candles'],m['15']['candles'])
    assert r['status']=='RECOVERED_AND_RECONCILED'
    assert r['signal_ready'] is False and r['decision']=='NO_TRADE'

def test_empty_broker_history_fails_closed():
    r=inspect_day(date(2026,11,10),[],[],[])
    assert r['status']=='ACTION_REQUIRED'
    assert 'BROKER_RETURNED_NO_1M_CANDLES' in r['quality_flags']

def test_partial_history_fails_closed():
    one=sample(300);m=build_timeframes(one)['timeframes']
    assert inspect_day(date(2026,11,10),one,m['5']['candles'],m['15']['candles'])['status']=='ACTION_REQUIRED'

def test_wrong_date_fails_closed():
    one=sample();m=build_timeframes(one)['timeframes']
    assert 'CANDLE_DATE_MISMATCH' in inspect_day(date(2026,11,11),one,m['5']['candles'],m['15']['candles'])['quality_flags']

def test_broker_mismatch_fails_closed():
    one=sample();m=build_timeframes(one)['timeframes']; five=[dict(x) for x in m['5']['candles']];five[0]['close']+=5
    assert inspect_day(date(2026,11,10),one,five,m['15']['candles'])['status']=='ACTION_REQUIRED'
