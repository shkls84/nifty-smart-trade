import asyncio
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from history_backfill import backfill, combine_history, session_dates, save_day, load_day

IST=ZoneInfo('Asia/Kolkata')
def bars(day, count=375):
    start=datetime(day.year,day.month,day.day,9,15,tzinfo=IST)
    return [{'timestamp':(start+timedelta(minutes=i)).astimezone(timezone.utc).isoformat(),
             'open':100+i*.01,'high':101+i*.01,'low':99+i*.01,'close':100.5+i*.01,'volume':0}
            for i in range(count)]

def test_session_dates_skip_weekend():
    assert [x.isoformat() for x in session_dates(date(2026,11,16),2)] == ['2026-11-12','2026-11-13']

def test_history_fills_15m_ema50():
    r=combine_history([bars(date(2026,11,12)),bars(date(2026,11,13))],bars(date(2026,11,16),200),now=datetime(2026,11,16,13,0,tzinfo=IST))
    assert r['timeframes']['15']['indicator_ready']['ema50']
    assert r['timeframes']['5']['indicator_ready']['ema50']
    assert r['decision']=='NO_TRADE' and not r['signal_enabled']

def test_incomplete_group_excluded():
    data=bars(date(2026,11,16),15)
    data.pop(5)
    r=combine_history([],data,now=datetime(2026,11,16,10,0,tzinfo=IST))
    assert r['timeframes']['15']['complete_count']==0
    assert r['quality_flags']

def test_sqlite_cache(tmp_path):
    p=str(tmp_path/'nested'/'history.sqlite')
    save_day(p,'NSE_INDEX|Nifty 50','2026-11-13',bars(date(2026,11,13)))
    assert len(load_day(p,'NSE_INDEX|Nifty 50','2026-11-13'))==375
    assert load_day(p,'different','2026-11-13') is None

def test_backfill_missing_day_fails_closed(monkeypatch):
    monkeypatch.delenv('NST_HISTORY_DB_PATH',raising=False)
    async def fake_fetch(interval, trading_date=None):
        if trading_date: raise RuntimeError('offline')
        return {'candles':bars(date(2026,11,16),30)}
    r=asyncio.run(backfill(fake_fetch,today=date(2026,11,16),previous=2))
    assert not r['backfill_complete'] and r['history_sessions_complete']==0
    assert not r['signal_enabled'] and r['decision']=='NO_TRADE'

def test_backfill_complete(monkeypatch):
    monkeypatch.delenv('NST_HISTORY_DB_PATH',raising=False)
    async def fake_fetch(interval, trading_date=None):
        return {'candles':bars(trading_date or date(2026,11,16),375)}
    r=asyncio.run(backfill(fake_fetch,today=date(2026,11,16),previous=2))
    assert r['backfill_complete'] and r['timeframes']['15']['indicator_ready']['ema50']
