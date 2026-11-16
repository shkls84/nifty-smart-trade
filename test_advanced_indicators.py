from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from indicators import analyze, macd_components, atr
from history_backfill import session_dates, verified_closed_dates

def bars(n=60):
    start=datetime(2026,11,13,9,15,tzinfo=ZoneInfo('Asia/Kolkata'))
    return [{'timestamp':(start+timedelta(minutes=i)).astimezone(timezone.utc).isoformat(), 'open':100+i*.2, 'high':101+i*.2, 'low':99+i*.2, 'close':100.5+i*.2, 'volume':0} for i in range(n)]

def test_macd_signal_warmup():
    assert macd_components(list(range(25))) == (None,None,None)
    assert macd_components(list(range(26)))[1] is None
    assert macd_components(list(range(34)))[1] is not None

def test_macd_histogram_identity():
    a=analyze(bars(80))
    assert abs(a['macd_histogram']-(a['macd_line']-a['macd_signal'])) < 1e-10

def test_atr_warmup_and_positive():
    assert atr(bars(14)) is None
    assert abs(atr(bars(15))-2) < 1e-9

def test_research_guard():
    a=analyze(bars(80))
    assert a['decision']=='NO_TRADE' and not a['trading_ready']

def test_calendar_override_only_explicit(monkeypatch):
    monkeypatch.setenv('NST_VERIFIED_MARKET_CLOSED_DATES','2026-11-10,invalid')
    assert '2026-11-10' in verified_closed_dates()
    assert [x.isoformat() for x in session_dates(date(2026,11,16),4)] == ['2026-11-09','2026-11-11','2026-11-12','2026-11-13']

def test_calendar_no_unverified_assumption(monkeypatch):
    monkeypatch.delenv('NST_VERIFIED_MARKET_CLOSED_DATES',raising=False)
    assert date(2026,11,10) in session_dates(date(2026,11,16),5)
