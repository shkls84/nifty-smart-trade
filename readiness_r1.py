"""Shared regular-session and completed-candle freshness policy. Not broker certification."""
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from nse_calendar_2026 import session_status
IST = ZoneInfo('Asia/Kolkata')
BUILD = 'R1-20261124-readiness2'

def regular_session_open(now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        return False
    local = now.astimezone(IST)
    return (local.year == 2026 and local.weekday() < 5
            and session_status(local.date())['status'] != 'VERIFIED_HOLIDAY'
            and (9,15) <= (local.hour,local.minute) < (15,30))

def candle_freshness(mtf, now=None):
    now = now or datetime.now(timezone.utc)
    reasons = []
    if not regular_session_open(now):
        reasons.append('REGULAR_MARKET_SESSION_CLOSED_OR_UNVERIFIED')
    evidence = {}
    for period in (5,15):
        age = None
        try:
            bars = mtf['timeframes'][str(period)]['candles']
            start = datetime.fromisoformat(bars[-1]['timestamp'].replace('Z','+00:00'))
            if start.tzinfo is not None and now.tzinfo is not None:
                age = (now - start - timedelta(minutes=period)).total_seconds()
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            pass
        fresh = age is not None and 0 <= age <= period*60+60
        evidence[str(period)] = {'close_age_seconds': age, 'fresh': fresh, 'max_close_age_seconds': period*60+60}
        if not fresh:
            reasons.append(f'CANDLE_{period}M_FRESHNESS_UNVERIFIED')
    return {'gate_passed': not reasons, 'blockers': reasons, 'timeframes': evidence}
