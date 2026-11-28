"""Audit-only adapter. Never promotes unverified uploaded data to certified holdout."""
import hashlib,json
from datetime import date,datetime,timedelta
from strategy28_r1 import run as holdout_run
from strategy27_r1 import IST
BUILD='R1-20261128-strategy32-audit1'
def run(data):
    if data.get('build')!='R1-20261128-strategy31-bulk4' or data.get('complete') is not True or data.get('state')!='COMPLETE' or data.get('research_only') is not True or data.get('automatic_trading') is not False: raise ValueError('INVALID_SOURCE')
    days=data['days']; requested=data['requested_days']; dates=[date.fromisoformat(x) for x in requested]
    if not dates or len(dates)>14 or dates[0]<=date(2026,11,23) or dates!=[dates[0]+timedelta(days=i) for i in range(len(dates))] or [d['requested_day'] for d in days]!=requested: raise ValueError('INVALID_DATES')
    rows=[]; coverage=[]
    for d in days:
        if d['status'] not in ('DAY_COMPLETE','CALENDAR_EXCLUDED') or d['day']!=d['requested_day']: raise ValueError('INCOMPLETE_DAY')
        records=d.get('records',[])
        if d['status']=='CALENDAR_EXCLUDED' and records: raise ValueError('EXCLUDED_DAY_HAS_EVENTS')
        coverage.append(dict(day=d['day'],status=d['status'],events=len(records),listing_verified=d.get('historical_listing_verified') is True))
        for r in records:
            t=datetime.fromisoformat(r['event']['timestamp'])
            if t.tzinfo is None or str(t.astimezone(IST).date())!=d['day']: raise ValueError('EVENT_DATE_MISMATCH')
            rows.append(r)
    h=hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    adapted=dict(build='R1-20261128-strategy26-warmup1',complete=True,research_only=True,automatic_trading=False,dataset_hash=h,total=len(rows),processed=len(rows),records=[dict(r,offset=i,dataset_hash=h) for i,r in enumerate(rows)])
    scenario=holdout_run(adapted) if rows else None
    return dict(build=BUILD,status='AUDIT_ONLY',research_only=True,automatic_trading=False,decision='NO_TRADE',holdout_eligible=False,coverage=coverage,events=len(rows),scenario=scenario,blockers=['HISTORICAL_LISTING_NOT_INDEPENDENTLY_VERIFIED','RAW_CANDLE_RECONCILIATION_NOT_AVAILABLE','SOURCE_NOT_AUTHENTICATED','INSUFFICIENT_SAMPLE'],dataset_hash=h)
