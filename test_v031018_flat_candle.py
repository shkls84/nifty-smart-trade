from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo
from indicators import patterns, analyze
from history_recovery_gate import inspect_day, SessionValidationError
from mtf_engine import build_timeframes

def test_flat_candle_is_valid_without_pattern():
    row = {'open':100.,'high':100.,'low':100.,'close':100.}
    assert patterns([row]) == []
    assert analyze([{**row,'timestamp':'2026-11-13T09:15:00+05:30'}]*60)['ema50'] == 100.

def test_full_flat_session_reconciles():
    ist=ZoneInfo('Asia/Kolkata')
    start=datetime(2026,11,13,9,15,tzinfo=ist)
    one=[{'timestamp':(start+timedelta(minutes=i)).isoformat(),'open':100.,'high':100.,'low':100.,'close':100.,'volume':0} for i in range(375)]
    tf=build_timeframes(one)['timeframes']
    result=inspect_day(date(2026,11,13),one,tf['5']['candles'],tf['15']['candles'])
    assert result['status']=='RECOVERED_AND_RECONCILED'
    assert result['one_minute_count']==375
    assert result['signal_ready'] is False and result['decision']=='NO_TRADE'

def test_bad_timestamp_fails_closed_with_stage():
    row={'timestamp':'bad','open':100.,'high':100.,'low':100.,'close':100.}
    result=inspect_day(date(2026,11,13),[row],[],[])
    assert result['signal_ready'] is False
    assert 'INVALID_CANDLES' in result['quality_flags']
