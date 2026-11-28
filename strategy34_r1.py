import asyncio, hashlib, json
from datetime import date
BUILD='R1-20261128-strategy34-retry1'
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
async def run(day,old,collect,timeout=110):
    if day != old.get('day') or date.fromisoformat(day)<=date(2026,11,23):raise ValueError('invalid day')
    attempts=[]; captures=[]
    for i in range(2):
        try:
            fresh,captures=await asyncio.wait_for(collect(date.fromisoformat(day)),timeout)
            status=fresh.get('status');attempts.append(status)
            if status=='DAY_COMPLETE':break
        except Exception as e: attempts.append(type(e).__name__);fresh={};captures=[]
    match=fresh.get('status')==old.get('status')=='DAY_COMPLETE' and digest(fresh.get('records',[]))==digest(old.get('records',[]))
    return dict(build=BUILD,day=day,status='MATCH' if match else 'RECONCILIATION_BLOCKED',attempts=attempts,original_hash=digest(old.get('records',[])),fresh_hash=digest(fresh.get('records',[])),captures=captures,research_only=True,automatic_trading=False,holdout_eligible=False,independent_source_verified=False,raw_candle_reconciled=False,historical_listing_verified=False,decision='NO_TRADE')
