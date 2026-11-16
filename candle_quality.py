"""NST v0.3.1: read-only exchange candle history and integrity checks.

The returned REST OHLC is exchange/API-sourced; this module never treats
sampled websocket ticks as verified candles and never enables trading.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Query

router = APIRouter()
IST = ZoneInfo('Asia/Kolkata')


def audit_candles(candles, interval, now=None):
    now = now or datetime.now(timezone.utc)
    valid, rejected, duplicates = [], [], 0
    seen = set()
    for row in candles:
        try:
            ts = datetime.fromisoformat(str(row['timestamp']).replace('Z', '+00:00'))
            if ts.tzinfo is None: raise ValueError('timezone missing')
            ts = ts.astimezone(timezone.utc)
            o,h,l,c = (float(row[k]) for k in ('open','high','low','close'))
            if not (0 < l <= min(o,c) <= max(o,c) <= h): raise ValueError('OHLC invalid')
            if ts in seen:
                duplicates += 1
                continue
            seen.add(ts)
            if ts + timedelta(minutes=interval) > now:
                continue  # never analyse forming candles
            valid.append({'timestamp':ts.isoformat(),'open':o,'high':h,'low':l,'close':c,'volume':row.get('volume')})
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            rejected.append(str(exc))
    valid.sort(key=lambda r:r['timestamp'])
    gaps = []
    for prev, curr in zip(valid,valid[1:]):
        a=datetime.fromisoformat(prev['timestamp']).astimezone(IST)
        b=datetime.fromisoformat(curr['timestamp']).astimezone(IST)
        # Only flag missing bars within same regular NSE cash session.
        if a.date()==b.date() and a.weekday()<5 and (9,15)<=(a.hour,a.minute)<(15,30) and (9,15)<=(b.hour,b.minute)<=(15,30):
            missing=int((b-a).total_seconds()//(60*interval))-1
            if missing>0: gaps.append({'after':prev['timestamp'],'before':curr['timestamp'],'missing_bars':missing})
    return {'bars':valid,'closed_count':len(valid),'rejected_count':len(rejected),'duplicate_count':duplicates,
            'session_gaps':gaps,'last_closed':valid[-1]['timestamp'] if valid else None,
            'ready_for_early_monitor':len(valid)>=30 and not gaps and not rejected,
            'quality_flags':(["INSUFFICIENT_HISTORY"] if len(valid)<30 else []) +
                            (["SESSION_GAPS"] if gaps else []) + (["INVALID_CANDLES"] if rejected else []) +
                            (["DUPLICATE_CANDLES"] if duplicates else [])}


@router.get('/api/candle-quality')
async def candle_quality(interval: int = Query(1, ge=1, le=15)):
    if interval not in (1,5,15): raise HTTPException(400,'Only 1m, 5m, 15m')
    # Late import avoids circular dependency during application startup.
    from main import fetch_candles
    payload=await fetch_candles(interval)
    report=audit_candles(payload['candles'],interval)
    return {'instrument_key':payload['instrument_key'],'interval_minutes':interval,
            'source':'upstox_rest_intraday','exchange_ohlc_source':True,
            'independently_reconciled':False,'persistence_enabled':False,
            'research_only':True,'decision':'NO_TRADE','signal_enabled':False,
            'note':'Read-only diagnostics; API OHLC not yet independently reconciled or persisted.',
            **report}
