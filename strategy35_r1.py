import hashlib,json,math
from datetime import datetime,date,time,timedelta,timezone
BUILD='R1-20261128-strategy35-integrity1'
IST=timezone(timedelta(hours=5,minutes=30))
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def run(data):
    if not data.get('complete'):raise ValueError('incomplete')
    reports=[]; groups={}; coverage=[]
    for day in data['days']:
        captures=day['result'].get('captures',[]);coverage.append({'day':day['day'],'captures':len(captures)})
        for c in captures:
            rows=c['candles']; premium=c['source']=='Upstox premium'; n=1 if premium else int(c['interval']); d=day['day'] if premium else c['day']; start=datetime.combine(date.fromisoformat(d),time(9,15),IST); expected={start+timedelta(minutes=i) for i in range(0,375,n)}; seen={}; invalid=duplicate=outside=0
            for row in rows:
                try:
                    a=row[:6] if premium else [row[k] for k in ('timestamp','open','high','low','close','volume')]; t=datetime.fromisoformat(a[0]); assert t.tzinfo is not None; t=t.astimezone(IST); o,h,l,cl,v=map(float,a[1:]); assert all(map(math.isfinite,(o,h,l,cl,v))) and l>0 and l<=min(o,cl)<=max(o,cl)<=h and v>=0
                except (ValueError,TypeError,KeyError,AssertionError,IndexError):invalid+=1;continue
                if t not in expected:outside+=1;continue
                if t in seen:duplicate+=1;continue
                seen[t]=(o,h,l,cl,v)
            hash_ok=digest(rows)==c['sha256']; missing=len(expected-set(seen)); r=dict(day=d,interval=n,source=c['source'],instrument=c.get('instrument',c.get('path')),period='training_or_warmup' if d<='2026-11-23' else 'holdout_period',rows=len(rows),valid=len(seen),missing=missing,duplicate=duplicate,outside=outside,invalid=invalid,hash_ok=hash_ok,strict_pass=hash_ok and not any((missing,duplicate,outside,invalid)));reports.append(r)
            if not premium:groups[(d,c.get('instrument'),n)]=seen
    aggregation=[]
    for (d,key,n),target in groups.items():
        if n not in (5,15):continue
        base=groups.get((d,key,1),{}); compared=mismatch=unavailable=0
        for t,row in target.items():
            chunk=[base.get(t+timedelta(minutes=i)) for i in range(n)]
            if any(x is None for x in chunk):unavailable+=1;continue
            agg=(chunk[0][0],max(x[1] for x in chunk),min(x[2] for x in chunk),chunk[-1][3],sum(x[4] for x in chunk));compared+=1
            if any(abs(a-b)>1e-6 for a,b in zip(agg,row)):mismatch+=1
        aggregation.append(dict(day=d,interval=n,compared=compared,mismatch=mismatch,unavailable=unavailable))
    return dict(build=BUILD,research_only=True,automatic_trading=False,holdout_eligible=False,decision='NO_TRADE',independent_source_verified=False,coverage=coverage,captures=reports,aggregation=aggregation,blockers=['INDEPENDENT_SOURCE_NOT_VERIFIED','HISTORICAL_LISTING_NOT_VERIFIED','INSUFFICIENT_SAMPLE','RAW_COVERAGE_INCOMPLETE'])
