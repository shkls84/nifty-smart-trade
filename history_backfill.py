"""NST v0.3.7: bounded, read-only multi-session 1m history backfill.

SQLite is optional and explicitly configured via NST_HISTORY_DB_PATH; no orders.
No market-holiday assumption: unavailable sessions are reported, not fabricated.
"""
import asyncio
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from candle_quality import audit_candles
from mtf_engine import build_timeframes

IST = ZoneInfo('Asia/Kolkata')
_LOCK = asyncio.Lock()


def db_path():
    return os.getenv('NST_HISTORY_DB_PATH', '').strip()


def _connect(path):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), timeout=5)
    conn.execute('CREATE TABLE IF NOT EXISTS daily_history (instrument TEXT NOT NULL, day TEXT NOT NULL, fetched_at TEXT NOT NULL, candles TEXT NOT NULL, PRIMARY KEY(instrument,day))')
    return conn


def load_day(path, instrument, day):
    if not path or not Path(path).exists():
        return None
    with _connect(path) as conn:
        row = conn.execute('SELECT candles FROM daily_history WHERE instrument=? AND day=?', (instrument, day)).fetchone()
    return json.loads(row[0]) if row else None


def save_day(path, instrument, day, candles):
    if not path:
        return False
    with _connect(path) as conn:
        conn.execute('INSERT OR REPLACE INTO daily_history VALUES (?,?,?,?)', (instrument, day, datetime.now(timezone.utc).isoformat(), json.dumps(candles)))
    return True


def verified_closed_dates():
    """Only operator-verified dates, no inferred NSE holiday calendar.

    Example NST_VERIFIED_MARKET_CLOSED_DATES=2026-11-10,2026-12-25
    """
    raw = os.getenv('NST_VERIFIED_MARKET_CLOSED_DATES', '')
    dates = set()
    for item in raw.split(','):
        item = item.strip()
        if not item:
            continue
        try:
            if datetime.strptime(item, '%Y-%m-%d').date().isoformat() == item:
                dates.add(item)
        except ValueError:
            continue
    return dates


def session_dates(today, previous=4):
    dates = []
    closed = verified_closed_dates()
    cursor = today - timedelta(days=1)
    while len(dates) < previous:
        if cursor.weekday() < 5 and cursor.isoformat() not in closed:
            dates.append(cursor)
        cursor -= timedelta(days=1)
    return list(reversed(dates))


def combine_history(day_batches, intraday, now=None):
    now = now or datetime.now(timezone.utc)
    rows = [bar for batch in day_batches for bar in batch] + list(intraday)
    report = audit_candles(rows, 1, now=now)
    mtf = build_timeframes(rows, now=now)
    # Fail closed if duplicate/invalid/gap observations exist in the combined feed.
    flags = list(report['quality_flags'])
    for period in ('1', '5', '15'):
        entry = mtf['timeframes'][period]
        entry['indicator_ready'] = {key: entry['analysis'].get(key) is not None for key in ('ema9','ema21','ema50','rsi14','macd_line','macd_signal','macd_histogram','atr14')}
    return {'timeframes': mtf['timeframes'], 'quality': {k:v for k,v in report.items() if k != 'bars'},
            'quality_flags':flags, 'research_only':True,'decision':'NO_TRADE','signal_enabled':False,
            'independently_reconciled':False}


async def backfill(fetch, today=None, previous=4):
    today = today or datetime.now(IST).date()
    if previous < 1 or previous > 5:
        raise ValueError('previous must be between 1 and 5')
    key = os.getenv('NIFTY_INSTRUMENT_KEY', 'NSE_INDEX|Nifty 50')
    path = db_path()
    history = []
    sessions = []
    skipped_verified = []
    cursor = today - timedelta(days=1)
    closed = verified_closed_dates()
    while cursor >= today - timedelta(days=16):
        if cursor.weekday() < 5 and cursor.isoformat() in closed:
            skipped_verified.append(cursor.isoformat())
        cursor -= timedelta(days=1)
    async with _LOCK:
        for day in session_dates(today, previous):
            daystr = day.isoformat()
            cached = load_day(path, key, daystr)
            if cached is not None:
                rows, source = cached, 'sqlite_cache'
            else:
                try:
                    payload = await fetch(1, day)
                    rows, source = payload['candles'], 'upstox_historical_1m'
                    # Persist only complete, internally valid historical sessions.
                    audit = audit_candles(rows, 1, now=datetime.now(timezone.utc))
                    if rows and not audit['quality_flags'] and len(audit['bars']) == 375:
                        save_day(path, key, daystr, audit['bars'])
                except Exception as exc:
                    # Don't conceal upstream errors; expose typed diagnostic, not secrets.
                    sessions.append({'date':daystr,'status':'UNAVAILABLE','error_type':type(exc).__name__,'remediation':'CHECK_BROKER_HISTORICAL_ACCESS_OR_VERIFIED_MARKET_CALENDAR'})
                    continue
            audit = audit_candles(rows, 1)
            valid = len(audit['bars']) == 375 and not audit['quality_flags']
            sessions.append({'date':daystr,'status':'COMPLETE' if valid else 'INCOMPLETE',
                             'count':len(audit['bars']),'source':source,'quality_flags':audit['quality_flags'],
                             'remediation':None if valid else ('NO_CANDLES_RETURNED_VERIFY_TRADING_SESSION' if not rows else 'REVIEW_INCOMPLETE_OR_INVALID_SESSION')})
            if valid:
                history.append(audit['bars'])
        try:
            live = await fetch(1)
            intraday = live['candles']
        except Exception as exc:
            sessions.append({'date':today.isoformat(),'status':'UNAVAILABLE','error_type':type(exc).__name__})
            intraday = []
    result = combine_history(history, intraday)
    result['sessions'] = sessions
    result['verified_closed_dates_skipped'] = skipped_verified
    result['instrument_key'] = key
    result['persistence_enabled'] = bool(path)
    result['persistence_mode'] = 'sqlite_configured' if path else 'disabled'
    result['persistence_durable'] = os.getenv('NST_HISTORY_STORAGE_DURABLE', '').lower() == 'true' if path else False
    result['history_sessions_complete'] = len(history)
    result['history_sessions_requested'] = previous
    result['missing_sessions'] = [s['date'] for s in sessions if s.get('status') != 'COMPLETE' and s.get('date') != today.isoformat()]
    result['history_repair_status'] = 'COMPLETE' if not result['missing_sessions'] else 'ACTION_REQUIRED'
    result['backfill_complete'] = len(history) == previous and bool(intraday) and not result['quality_flags']
    return result
