from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from mtf_warmup import build_warmup, compare_bars

IST = ZoneInfo('Asia/Kolkata')

def session(day, n=375):
    start = datetime.fromisoformat(day + 'T09:15:00').replace(tzinfo=IST)
    return [{'timestamp': (start+timedelta(minutes=i)).isoformat(),
             'open': 25000+i, 'high': 25002+i, 'low': 24999+i,
             'close': 25001+i, 'volume': 0} for i in range(n)]

def aggregate(bars, interval):
    return [{'timestamp': bars[i]['timestamp'], 'open': bars[i]['open'],
             'high': max(x['high'] for x in bars[i:i+interval]),
             'low': min(x['low'] for x in bars[i:i+interval]),
             'close': bars[i+interval-1]['close'], 'volume': 0}
            for i in range(0, len(bars), interval)]

def test_multisession_warmup_and_reconciliation():
    sessions = [session('2026-11-17'), session('2026-11-18'), session('2026-11-19')]
    now = datetime(2026, 11, 21, tzinfo=timezone.utc)
    five = [x for s in sessions for x in aggregate(s, 5)]
    fifteen = [x for s in sessions for x in aggregate(s, 15)]
    result = build_warmup(sessions, five, fifteen, now=now)
    assert result['warmup']['complete_15m'] == 75
    assert result['independently_reconciled'] is True
    assert result['decision'] == 'NO_TRADE'
    assert result['signal_enabled'] is False

def test_reconciliation_missing_and_mismatch_fail_closed():
    bars = aggregate(session('2026-11-19'), 5)
    now = datetime(2026, 11, 21, tzinfo=timezone.utc)
    assert not compare_bars(bars, bars[:-1], 5, now)['verified']
    bad = [dict(x) for x in bars]
    bad[0]['high'] += 3
    assert not compare_bars(bars, bad, 5, now)['verified']
    assert not build_warmup([session('2026-11-19')], now=now)['independently_reconciled']
