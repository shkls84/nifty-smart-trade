import asyncio
from datetime import date
from history_backfill import backfill
from test_history_backfill import bars
from continuity_readiness import summarize_continuity

def test_missing_day_explained_and_no_trade(monkeypatch):
    monkeypatch.delenv("NST_HISTORY_DB_PATH",raising=False)
    async def fetch(interval,day=None):
        if day==date(2026,11,10):return {"candles":[]}
        return {"candles":bars(day or date(2026,11,16))}
    r=asyncio.run(backfill(fetch,today=date(2026,11,16),previous=4))
    assert r["missing_sessions"]==["2026-11-10"]
    assert r["history_repair_status"]=="ACTION_REQUIRED"
    assert r["sessions"][0]["remediation"]=="NO_CANDLES_RETURNED_VERIFY_TRADING_SESSION"
    x=summarize_continuity(r)
    assert x["missing_sessions"]==["2026-11-10"]
    assert not x["signal_ready"] and x["decision"]=="NO_TRADE"

def test_complete_history_reports_repaired(monkeypatch):
    monkeypatch.delenv("NST_HISTORY_DB_PATH",raising=False)
    async def fetch(interval,day=None):return {"candles":bars(day or date(2026,11,16))}
    r=asyncio.run(backfill(fetch,today=date(2026,11,16),previous=4))
    assert r["history_repair_status"]=="COMPLETE"
    assert r["missing_sessions"]==[]
    assert not r["signal_enabled"]
