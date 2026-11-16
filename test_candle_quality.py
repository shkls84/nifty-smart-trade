from datetime import datetime, timezone
from candle_quality import audit_candles

def bar(t, o=100, h=103, l=99, c=102):
    return {'timestamp':t,'open':o,'high':h,'low':l,'close':c,'volume':10}

def test_excludes_forming_and_rejects_bad_ohlc():
    now=datetime(2026,11,16,3,59,30,tzinfo=timezone.utc)
    x=audit_candles([bar('2026-11-16T03:50:00+00:00'),bar('2026-11-16T03:59:00+00:00'),bar('2026-11-16T03:51:00+00:00',h=90)],1,now)
    assert x['closed_count']==1
    assert x['rejected_count']==1
    assert not x['ready_for_early_monitor']

def test_duplicate_and_session_gap():
    now=datetime(2026,11,16,5,0,tzinfo=timezone.utc)
    x=audit_candles([bar('2026-11-16T03:50:00+00:00'),bar('2026-11-16T03:50:00+00:00'),bar('2026-11-16T03:53:00+00:00')],1,now)
    assert x['duplicate_count']==1
    assert x['session_gaps'][0]['missing_bars']==2

def test_session_boundary_not_false_gap():
    now=datetime(2026,11,17,5,0,tzinfo=timezone.utc)
    x=audit_candles([bar('2026-11-16T09:59:00+00:00'),bar('2026-11-17T03:45:00+00:00')],1,now)
    assert not x['session_gaps']
