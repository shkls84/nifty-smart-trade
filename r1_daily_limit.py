"""Read-only paper journal limit; never certifies external manual executions."""
from datetime import datetime
from zoneinfo import ZoneInfo
IST = ZoneInfo("Asia/Kolkata")

def observe_daily_limit(now, rows):
    try:
        if now.tzinfo is None: raise ValueError('naive clock')
        day=now.astimezone(IST).date()
        count=0
        for row in rows:
            t=datetime.fromisoformat(row['created_at'])
            if t.tzinfo is None or t>now: raise ValueError('invalid journal time')
            count+=int(t.astimezone(IST).date()==day)
        return dict(status='PAPER_LIMIT_REACHED' if count else 'PAPER_LIMIT_UNUSED',paper_count=count,limit=1,external_execution_verified=False)
    except (ValueError,TypeError,KeyError,AttributeError):
        return unavailable()

def unavailable():
    return dict(status='PAPER_LIMIT_UNAVAILABLE',paper_count=None,limit=1,external_execution_verified=False)

def journal_observation(now):
    from paper_tracker import _connect
    from contextlib import closing
    try:
        with closing(_connect()) as con:
            return observe_daily_limit(now,con.execute('SELECT created_at FROM paper_trades'))
    except Exception:
        return unavailable()
