"""Structural checks only; uploaded claims are not independent provenance."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

def audit(payload,result):
    blockers=['INDEPENDENT_SOURCE_NOT_VERIFIED']
    if not result.get('matched'): blockers.append('COMPARISON_NOT_MATCHED')
    if payload['kind']=='fills':
        return {'blockers':blockers+['BROKER_PROVENANCE_UNVERIFIED'],'eligible':False}
    interval=payload['interval_minutes']; tz=ZoneInfo('Asia/Kolkata')
    sessions={}; invalid=0
    if not result.get('error'):
        for row in payload['primary']:
            t=datetime.fromisoformat(row['timestamp']).astimezone(tz)
            minute=t.hour*60+t.minute
            if not (555<=minute<930) or (minute-555)%interval or t.second or t.microsecond: invalid+=1
            sessions.setdefault(t.date().isoformat(),set()).add(t)
    counts={day:len(ts) for day,ts in sorted(sessions.items())}
    expected=375//interval
    reference_counts={}
    reference_invalid=0
    if not result.get('error'):
        for row in payload['reference']:
            t=datetime.fromisoformat(row['timestamp']).astimezone(tz)
            minute=t.hour*60+t.minute
            if not (555<=minute<930) or (minute-555)%interval or t.second or t.microsecond: reference_invalid+=1
            reference_counts[t.date().isoformat()]=reference_counts.get(t.date().isoformat(),0)+1
    complete=bool(counts) and counts==reference_counts and all(n==expected for n in counts.values()) and not invalid and not reference_invalid and result.get('matched') is True
    if not complete: blockers.append('SESSION_COVERAGE_INCOMPLETE')
    if invalid or reference_invalid: blockers.append('OFF_GRID_CANDLES')
    blockers.extend(['HISTORICAL_LISTING_NOT_VERIFIED','TRADING_CALENDAR_NOT_VERIFIED','INDEPENDENT_BACKTEST_PENDING'])
    return {'session_counts':counts,'reference_session_counts':reference_counts,'reference_off_grid_candles':reference_invalid,'expected_regular_session_candles':expected,'regular_session_shape_complete':complete,'off_grid_candles':invalid,'contract_listing_verified':False,'eligible':False,'blockers':blockers}
