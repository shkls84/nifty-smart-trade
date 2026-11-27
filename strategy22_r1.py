"""Independent premium-entry/exit experiments on frozen Strategy21.1 records."""
from datetime import timedelta
from strategy_premium_r1 import quality, IST
from strategy_risk_r1 import stamp
from strategy_dynamic_r1 import levels
from strategy_mapping_r1 import evaluate
from strategy_bulk_r1 import SAFE, Store
from supabase_history import digest
BUILD='R1-20261127-strategy22'
SAFETY={**SAFE,'build':BUILD}

def experiment(signal, contract, rows, settings):
    base=evaluate(signal,contract,rows,**settings)
    bars,q=quality(rows,stamp(signal['timestamp']).astimezone(IST).date())
    out={'baseline':base}
    if not q['full_session']: return out
    t=stamp(signal['timestamp']).astimezone(IST)
    # Confirmation uses only completed premium bars, then enters on following open.
    prior=[b for b in bars if b[0]<t]
    if len(prior)<15:return out
    threshold=max(b[1][1] for b in prior[-5:])
    confirmed=next((b for b in bars if t<=b[0]<t+timedelta(minutes=5) and b[1][3]>threshold),None)
    out['trailing']=evaluate(signal,contract,rows,**settings,trailing=True)
    if confirmed is None:
        out['confirmation']={'status':'NO_CONFIRMATION'};return out
    shifted={**signal,'timestamp':confirmed[0].isoformat()}
    # evaluate enters one minute later; its ATR excludes confirmation bar conservatively.
    out['confirmation']=evaluate(shifted,contract,rows,**settings)
    out['confirmation_trailing']=evaluate(shifted,contract,rows,**settings,trailing=True)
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
