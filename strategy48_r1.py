"""Read-only session coverage and stable signal identity; never authorize orders."""
from datetime import datetime,timedelta
from hashlib import sha256
from strategy40_r1 import stamp, positive, IST
BUILD='R1-build48-safety-validation'
def coverage(mtf,now):
    start=now.astimezone(IST).replace(hour=9,minute=15,second=0,microsecond=0)
    end=min(now.astimezone(IST).replace(second=0,microsecond=0),start+timedelta(minutes=375))
    expected={start+timedelta(minutes=i) for i in range(max(0,int((end-start).total_seconds()//60)))}
    seen=set(); duplicates=invalid=0
    for row in mtf.get('timeframes',{}).get('1',{}).get('candles',[]):
        try:
            t=stamp(row['timestamp'])
            if t.date()!=start.date(): continue
            if t>=end: continue
            if t not in expected: invalid+=1; continue
            o,h,l,c=(row[k] for k in ('open','high','low','close'))
            if not all(positive(v) for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h: invalid+=1; continue
            if t in seen: duplicates+=1
            seen.add(t)
        except (ValueError,TypeError,KeyError,AttributeError): invalid+=1
    missing=sorted(expected-seen)
    return dict(expected=len(expected),observed=len(seen),missing=len(missing),duplicates=duplicates,invalid=invalid,first_missing=missing[0].isoformat() if missing else None,gate_passed=bool(expected) and not(missing or duplicates or invalid))
def report(result,snapshot):
    out=dict(result,build=BUILD,execution_limit_verified=False,external_execution_verified=False,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False)
    out['blockers']=list(result.get('blockers',[])); out['blockers'].append('BROKER_EXECUTION_LIMIT_UNVERIFIED')
    audit=(snapshot or {}).get('strategy48_coverage'); out['candle_coverage']=audit
    c=out.get('shadow_candidate'); out['signal_identity']=None
    out['daily_limit'] = ((snapshot or {}).get('frozen_trigger_observation') or {}).get('daily_limit')
    if c:
        if not audit or not audit.get('gate_passed'):
            out['blockers'].append('SESSION_COVERAGE_BLOCKED'); out['shadow_candidate']=None; out['status']='BLOCKED'
        else:
            try:
                identity='|'.join([stamp(c['anchor']).date().isoformat(),c['side'],c['rule'],stamp(c['anchor']).isoformat()])
                out['signal_identity']=sha256(identity.encode()).hexdigest()
            except (ValueError,TypeError,KeyError,AttributeError):
                out['shadow_candidate']=None; out['status']='BLOCKED'; out['blockers'].append('SIGNAL_IDENTITY_INVALID')
    return out
