"""Repeat collection reconciliation, not independent source certification."""
import hashlib,json,asyncio
from datetime import date
from strategy32_r1 import run as audit
BUILD='R1-20261128-strategy33-reconcile1'
def fingerprint(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
async def run(data,collect):
    original=audit(data)
    results=[]
    for day in data['days']:
        d=day['day']; old=day.get('records',[])
        try:
            fresh=await asyncio.wait_for(collect(date.fromisoformat(d)),timeout=75)
            new=fresh.get('records',[])
            match=fresh.get('status')==day['status'] and fingerprint(old)==fingerprint(new)
            results.append(dict(day=d,status='MATCH' if match else 'MISMATCH',fresh_status=fresh.get('status'),original_hash=fingerprint(old),fresh_hash=fingerprint(new),original_events=len(old),fresh_events=len(new),historical_listing_verified=False))
        except Exception as exc:
            results.append(dict(day=d,status='FETCH_FAILED',error_type=type(exc).__name__))
    return dict(build=BUILD,status='REPEAT_MATCH' if all(r['status']=='MATCH' for r in results) else 'RECONCILIATION_BLOCKED',days=results,dataset_hash=original['dataset_hash'],research_only=True,automatic_trading=False,decision='NO_TRADE',holdout_eligible=False,independent_source_verified=False,blockers=original['blockers'])
