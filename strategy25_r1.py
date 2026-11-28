"""Fixed-rule index/premium research on previously observed events, not independent validation."""
from datetime import timedelta
import hashlib
import json
from strategy24_r1 import confirmation, aligned
from strategy23_r1 import ema
from strategy_premium_r1 import quality, IST
from strategy_risk_r1 import stamp
from strategy_mapping_r1 import evaluate
from strategy_bulk_r1 import SAFE, opportunities
from supabase_history import digest
BUILD='R1-20261128-strategy25-pilot1'
SAFETY={**SAFE,'build':BUILD}
KEY='NSE_INDEX|Nifty 50'
EXPECTED_DATASET='4933ca8ee284006256f2e8736b8b85f474d919daad7e2e9434cce1844bd9ee69'
EXPECTED_RECORDS='b911254562d5c4c030b7ce7a62de30fc0d710bbe6277a37ea760efd5ac49de69'
EXPECTED_COUNT=181

def frozen_records(state):
    records=state.get('records',[])
    detail=dict(expected_count=EXPECTED_COUNT,record_count=len(records))
    if digest(state['events'])!=EXPECTED_DATASET:return None,dict(detail,status='FROZEN_DATASET_CHANGED')
    if len(records)!=EXPECTED_COUNT:return None,dict(detail,status='FROZEN_RECORD_COUNT_MISMATCH')
    groups=[r['event'] for r in records]
    fingerprint=hashlib.sha256(json.dumps(groups,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if fingerprint!=EXPECTED_RECORDS:return None,dict(detail,status='FROZEN_EVENT_MANIFEST_MISMATCH')
    return groups,None


def aggregate(bars,t,n):
    groups={}
    for ts,ohlc in bars:
        if ts+timedelta(minutes=1)>t: break
        start=ts.replace(minute=ts.minute-ts.minute%n)
        groups.setdefault(start,[]).append((ts,ohlc))
    return [(v[0][1][0],max(b[1][1] for b in v),min(b[1][2] for b in v),v[-1][1][3]) for k,v in sorted(groups.items()) if len(v)==n and k+timedelta(minutes=n)<=t]

def index_context(bars,t,side):
    direction=1 if side=='CE' else -1 if side=='PE' else 0
    if not direction: raise ValueError('invalid side')
    out={}
    for n in (5,15):
        a=aggregate(bars,t,n); xs=[b[3] for b in a]
        if len(xs)<6:return {'status':'INDEX_WARMUP_MISSING'}
        prior=a[-6:-1]; hi=max(b[1] for b in prior); lo=min(b[2] for b in prior)
        movement=sum(abs(y-x) for x,y in zip(xs[-6:-1],xs[-5:]))
        efficiency=abs(xs[-1]-xs[-6])/movement if movement else 0
        out[str(n)]={'aligned':direction*(ema(xs,3)-ema(xs,5))>0 and direction*(xs[-1]-ema(xs,5))>0,'efficiency':efficiency,'support':lo,'resistance':hi,'breakout':xs[-1]>hi if direction==1 else xs[-1]<lo}
    return {'status':'OK','frames':out,'aligned':all(v['aligned'] for v in out.values()),'trending':all(v['efficiency']>=.4 for v in out.values()),'breakout':out['5']['breakout']}

def experiment(signal,contract,rows,index_bars,settings):
    t=stamp(signal['timestamp']).astimezone(IST); bars,q=quality(rows,t.date()); ctx=index_context(index_bars,t,signal['side']); out={}
    confirmed=confirmation(bars,t) if q['full_session'] else None
    for name in ('index_aligned','index_trend','index_breakout','index_premium','index_premium_trailing'):
        ts=confirmed if name.startswith('index_premium') else t
        c=index_context(index_bars,ts,signal['side']) if ts else ctx
        ok=bool(ts and c.get('aligned'))
        if name!='index_aligned':ok=ok and c.get('trending',False)
        if name=='index_breakout':ok=ok and c.get('breakout',False)
        out[name]=evaluate({**signal,'timestamp':ts.isoformat()},contract,rows,**{**settings,'trailing':name.endswith('trailing')}) if ok else {'status':c['status'] if c['status']!='OK' else 'FILTER_NOT_MET'}
    return out,ctx

async def audit_one(store,remote,index_archive,fetch,job_id,offset):
    state=await store.load(job_id)
    if not state or 'events' not in state:return dict(SAFETY,status='FROZEN_JOB_REQUIRED')
    records=state['records']; groups,error=frozen_records(state)
    if error:return dict(SAFETY,**error)
    if offset>=len(records):return dict(SAFETY,status='OFFSET_EXHAUSTED')
    record=records[offset]; event=record['event']; day=stamp(event['timestamp']).astimezone(IST).date()
    days=sorted({stamp(g['timestamp']).astimezone(IST).date() for g in groups}); cutoff=days[max(1,int(len(days)*.7))] if len(days)>1 else None
    archive=await index_archive.load(KEY,day)
    if not archive:return dict(SAFETY,status='INDEX_ARCHIVE_MISSING')
    bars,q=quality(archive['1'],day)
    if not q['full_session']:return dict(SAFETY,status='INDEX_QUALITY_BLOCKED')
    response=await fetch('/v2/expired-instruments/option/contract',{'instrument_key':KEY,'expiry_date':record['expiry']}); contracts=response.get('data') or []; results=[]
    for item in record['results']:
        key=item.get('contract')
        if not key:continue
        matches=[c for c in contracts if c.get('instrument_key')==key]
        if len(matches)!=1:return dict(SAFETY,status='CONTRACT_UNVERIFIED')
        rows=await remote.load(key,day)
        if rows is None:return dict(SAFETY,status='PREMIUM_ARCHIVE_MISSING')
        variants,ctx=experiment({**event,'expiry':record['expiry']},matches[0],rows,bars,state['settings'])
        results.append(dict(moneyness=item['moneyness'],contract=key,variants=variants))
    return dict(SAFETY,status='RESEARCH_BATCH',offset=offset,next_offset=offset+1,processed=len(records),dataset_hash=digest(state['events']),event=event,results=results,index_context=index_context(bars,stamp(event['timestamp']).astimezone(IST),event['side']),split='later' if cutoff and day>=cutoff else 'earlier',split_cutoff=str(cutoff),historical_listing_verified=False,lot_size_source='broker metadata, independently unverified')
