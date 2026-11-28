"""Exploratory premium filters and retest; never authorizes execution."""
from datetime import timedelta
from strategy_premium_r1 import quality, IST
from strategy_risk_r1 import stamp
from strategy_mapping_r1 import evaluate
from strategy_dynamic_r1 import levels
from strategy_bulk_r1 import SAFE
from supabase_history import digest
BUILD='R1-20261128-strategy23-fresh1'
SAFETY={**SAFE,'build':BUILD}

def ema(xs,n):
    v=xs[0]
    for x in xs[1:]:v+=(x-v)*2/(n+1)
    return v

def features(prior):
    if len(prior)<35:return None
    xs=[b[1][3] for b in prior]
    ds=[b-a for a,b in zip(xs[-15:-1],xs[-14:])]; up=sum(max(d,0) for d in ds); dn=sum(max(-d,0) for d in ds)
    rsi=100*up/(up+dn) if up+dn else 50
    mac=[ema(xs[:i],12)-ema(xs[:i],26) for i in range(len(xs)-8,len(xs)+1)]
    atr=sum(max(b[1][1]-b[1][2],abs(b[1][1]-a[1][3]),abs(b[1][2]-a[1][3])) for a,b in zip(prior[-15:-1],prior[-14:]))/14
    return dict(ema=ema(xs,9)>ema(xs,21),rsi=50<=rsi<=75,macd=mac[-1]>ema(mac,9),atr=.005<=atr/xs[-1]<=.08)

def retest(bars,t):
    prior=[b for b in bars if b[0]<t]
    if len(prior)<15:return None
    threshold=max(b[1][1] for b in prior[-5:]); broken=False
    for ts,(o,h,l,c) in bars:
        if ts<t:continue
        if ts>=t+timedelta(minutes=10):break
        if broken and l<=threshold and c>threshold:return ts
        if c>threshold:broken=True
    return None

def partial(bars,t,contract,settings,base):
    if base.get('status')!='SCENARIO_COMPLETE':return base
    future=[b for b in bars if b[0]>=t+timedelta(minutes=1)]
    buy=base['entry']; plan=base['plan']; stop=plan['stop']; targets=plan['targets']; risk=buy-stop
    qty=contract['lot_size']; slip=settings['slippage']; fee=settings['fees']; fills=[]; ambiguous=False
    for _,(o,h,l,c) in future:
        if l<=stop:
            ambiguous=h>=targets[len(fills)]
            fills.extend([min(o,stop)]*(3-len(fills)));break
        while len(fills)<3 and h>=targets[len(fills)]:fills.append(targets[len(fills)])
        if len(fills)==3:break
        # Stop updates only for the following candle.
        if fills:stop=max(stop,buy,c-risk)
    if len(fills)<3:fills.extend([future[-1][1][3]]*(3-len(fills)))
    pnl=sum((max(0,p-slip)-buy)*qty-fee for p in fills)/3
    return dict(status='SCENARIO_COMPLETE',entry=buy,plan=plan,results=[dict(target=None,reason='PARTIAL',ambiguous=ambiguous,net_pnl=pnl)],quantity_basis='three whole lots; P&L normalized per lot; full round-trip cost per lot',scenario_only=True,quote_replay_eligible=False)

def experiment(signal,contract,rows,settings):
    t=stamp(signal['timestamp']).astimezone(IST); bars,q=quality(rows,t.date())
    base=evaluate(signal,contract,rows,**settings); out={'baseline':base}
    if not q['full_session']:return out
    f=features([b for b in bars if b[0]<t]); skip={'status':'FILTER_NOT_MET'}
    for k in ('ema','rsi','macd','atr'):
        out[k]=base if f and f[k] else skip
    out['combined']=base if f and sum(f.values())>=3 else skip
    ts=retest(bars,t)
    out['retest']=evaluate({**signal,'timestamp':ts.isoformat()},contract,rows,**settings) if ts else {'status':'NO_RETEST'}
    out['partial']=partial(bars,t,contract,settings,base)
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
