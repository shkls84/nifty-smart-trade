from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from strategy48_r1 import coverage

IST = ZoneInfo('Asia/Kolkata')

def candle(t):
    return {'timestamp': t.isoformat(), 'open': 100.0, 'high': 102.0,
            'low': 99.0, 'close': 101.0}

def test_coverage_reports_contiguous_missing_ranges_without_filling_them():
    start = datetime(2026, 12, 10, 9, 15, tzinfo=IST)
    now = datetime(2026, 12, 10, 9, 21, tzinfo=IST)
    rows = [candle(start + timedelta(minutes=i)) for i in (0, 1, 4)]
    result = coverage({'timeframes': {'1': {'candles': rows}}}, now)
    assert result['expected'] == 6
    assert result['observed'] == 3
    assert result['missing'] == 3
    assert result['missing_ranges'] == [
        {'start': '2026-12-10T09:17:00+05:30', 'end': '2026-12-10T09:18:00+05:30', 'count': 2},
        {'start': '2026-12-10T09:20:00+05:30', 'end': '2026-12-10T09:20:00+05:30', 'count': 1},
    ]
    assert result['last_expected'] == '2026-12-10T09:20:00+05:30'
    assert result['last_observed'] == '2026-12-10T09:19:00+05:30'
    assert result['trailing_missing'] is True
    assert result['gate_passed'] is False

def test_complete_coverage_has_no_missing_ranges():
    start = datetime(2026, 12, 10, 9, 15, tzinfo=IST)
    now = datetime(2026, 12, 10, 9, 20, tzinfo=IST)
    rows = [candle(start + timedelta(minutes=i)) for i in range(5)]
    result = coverage({'timeframes': {'1': {'candles': rows}}}, now)
    assert result['missing_ranges'] == []
    assert result['missing'] == 0
    assert result['trailing_missing'] is False
    assert result['gate_passed'] is True
