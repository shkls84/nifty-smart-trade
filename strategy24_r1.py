"""Predeclared premium confirmation experiments; not index trend or live signals."""
from datetime import timedelta
from strategy23_r1 import ema, experiment as baseline_experiment
from strategy_premium_r1 import quality, IST
from strategy_risk_r1 import stamp
from strategy_mapping_r1 import evaluate
from strategy_bulk_r1 import SAFE
from supabase_history import digest
BUILD='R1-20261128-strategy24-pilot1'
SAFETY={**SAFE,'build':BUILD}

def confirmed_closes(bars,t,n):
    groups={}
    for ts,ohlc in bars:
        if ts+timedelta(minutes=1)>t:break
        start=ts.replace(minute=ts.minute-ts.minute%n)
        groups.setdefault(start,[]).append((ts,ohlc))
    return [v[-1][1][3] for k,v in sorted(groups.items()) if len(v)==n and k+timedelta(minutes=n)<=t]

def aligned(bars,t):
    for n in (5,15):
        xs=confirmed_closes(bars,t,n)
        if len(xs)<5 or not (xs[-1]>ema(xs,5) and ema(xs,3)>ema(xs,5)):return False
    return True

def confirmation(bars,t):
    for ts,(o,h,l,c) in bars:
        end=ts+timedelta(minutes=1)
        if ts<t:continue
        if end>t+timedelta(minutes=10):break
        prior=[b for b in bars if b[0]<ts][-5:]
        if len(prior)==5 and c>o and c>max(b[1][1] for b in prior) and aligned(bars,end):return end
    return None

def experiment(signal,contract,rows,settings):
    t=stamp(signal['timestamp']).astimezone(IST); bars,q=quality(rows,t.date())
    out=baseline_experiment(signal,contract,rows,settings)
    ts=confirmation(bars,t) if q['full_session'] else None
    for name,trail in [('confirmed',False),('confirmed_trailing',True)]:
        out[name]=evaluate({**signal,'timestamp':ts.isoformat()},contract,rows,**{**settings,'trailing':trail}) if ts else {'status':'NO_CONFIRMATION'}
    return out
async def audit_one(store, remote, fetch, job_id, offset):
    state=await store.load(job_id)
    if not state or 'events' not in state:return dict(SAFETY,status='FROZEN_JOB_REQUIRED')
    records=state['records']
    if offset>=len(records):return dict(SAFETY,status='OFFSET_EXHAUSTED',processed=len(records))
    record=records[offset]; event=record['event']; day=stamp(event['timestamp']).astimezone(IST).date()
    response=await fetch('/v2/expired-instruments/option/contract',{'instrument_key':'NSE_INDEX|Nifty 50','expiry_date':record['expiry']})
    contracts=response.get('data') or []; results=[]
    for item in record['results']:
        key=item.get('contract')
        if not key:continue
        matches=[c for c in contracts if c.get('instrument_key')==key]
        if len(matches)!=1:return dict(SAFETY,status='CONTRACT_UNVERIFIED',offset=offset)
        rows=await remote.load(key,day)
        if rows is None:return dict(SAFETY,status='PREMIUM_ARCHIVE_MISSING',offset=offset)
        variants=experiment({**event,'expiry':record['expiry']},matches[0],rows,state['settings'])
        results.append(dict(moneyness=item['moneyness'],contract=key,variants=variants))
    return dict(SAFETY,status='RESEARCH_BATCH',offset=offset,next_offset=offset+1,processed=len(records),dataset_hash=digest(state['events']),event=event,results=results,historical_listing_verified=False,lot_size_source='broker expired contract metadata, independently unverified')
