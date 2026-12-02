"""Bounded, explicit historical research batches; no trading side effects."""
from datetime import datetime, timedelta, timezone, time
from zoneinfo import ZoneInfo
from mtf_warmup import build_warmup
from strategy_comparison_r1 import compare
from nse_calendar_2026 import session_status
import asyncio
BUILD='R1-20261124-strategy5'
IST=ZoneInfo('Asia/Kolkata')

def full_session(rows, day, interval):
    start=datetime.combine(day,datetime.min.time(),IST).replace(hour=9,minute=15)
    expected={start+timedelta(minutes=i) for i in range(0,375,interval)}
    try:
        stamps=[datetime.fromisoformat(r['timestamp'].replace('Z','+00:00')) for r in rows]
        return all(t.tzinfo is not None for t in stamps) and len(stamps)==len(expected) and set(stamps)==expected
    except (ValueError,TypeError,KeyError): return False

async def collect(days, fetch, now=None, allow_closed_today=False):
    now=now or datetime.now(timezone.utc)
    accepted=[]; failures=[]; one=[]; five=[]; fifteen=[]
    for day in sorted(set(days)):
        if day>now.astimezone(IST).date() or (day==now.astimezone(IST).date() and not (allow_closed_today and now.astimezone(IST).time()>=time(15,45))) or session_status(day)['status']!='NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED':
            failures.append({'date':str(day),'reason':'SESSION_INELIGIBLE'}); continue
        try:
            rows=[]
            for interval in (1,5,15):
                payload=await asyncio.wait_for(fetch(interval,day),timeout=20)
                bars=payload['candles']
                if not full_session(bars,day,interval): raise ValueError('Incomplete session')
                rows.append(bars)
            audit=build_warmup([rows[0]],rows[1],rows[2],now=now)
            if any(not v['aggregated_count'] or v['matched_count']!=v['aggregated_count'] or v['mismatch_count'] or set(v['direct_quality_flags'])-{'INSUFFICIENT_HISTORY'} for v in audit['reconciliation'].values()) or audit['quality']['quality_flags']: raise ValueError('Reconciliation failed')
            accepted.append(str(day)); one.append(rows[0]); five.extend(rows[1]); fifteen.extend(rows[2])
        except Exception as exc:
            failures.append({'date':str(day),'reason':type(exc).__name__})
    mtf=build_warmup(one,five,fifteen,now=now)
    result=compare(mtf)
    result.update(strategy_build=BUILD,accepted_sessions=accepted,requested_sessions=len(set(days)),fetch_failures=failures,sample_target_met=len(accepted)>=60 and not failures and result['historical_source_reconciled'] and result['development']['baseline']['observations']>0 and result['holdout']['baseline']['observations']>0)
    return result
