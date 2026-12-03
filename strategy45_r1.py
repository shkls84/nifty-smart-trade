"""Read-only consolidated dashboard; no order authorization."""
from strategy41_r1 import observe
from strategy40_r1 import positive
BUILD='R1-build45-dashboard'
def eligible_rows(rows, side):
    if side not in ('CE','PE') or not isinstance(rows,list): return []
    spots=[r.get('underlying_spot_price') for r in rows if isinstance(r,dict) and positive(r.get('underlying_spot_price'))]
    if not spots or max(spots)-min(spots)>max(spots)*.0001: return []
    out=[]
    for r in rows:
        if not isinstance(r,dict): continue
        s=r.get('strike_price')
        if not positive(s) or not (s<min(spots) if side=='CE' else s>max(spots)): continue
        if sum(isinstance(x,dict) and x.get('strike_price')==s for x in rows)!=1: continue
        c=r.get('call_options' if side=='CE' else 'put_options') or {}
        if not isinstance(c,dict) or not c.get('instrument_key'): continue
        q=c.get('market_data') or {}
        if not isinstance(q,dict): continue
        b,a=q.get('bid_price'),q.get('ask_price')
        if all(positive(x) for x in (b,a,q.get('volume'),q.get('oi'))) and b<=a and (a-b)/((a+b)/2)<=.03: out.append(r)
    return sorted(out,key=lambda r:r['strike_price'],reverse=side=='CE')
def report(snapshot, market_open):
    base=dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,shadow_candidate=None,confidence='UNVERIFIED',external_execution_verified=False)
    if not market_open or snapshot is None:
        status='MARKET_CLOSED' if not market_open else 'WORKER_EVIDENCE_PENDING'
        return dict(base,status=status,blockers=[status,'LIVE_CERTIFICATION_PENDING'])
    result=observe(snapshot); result.update(base,shadow_candidate=result.get('shadow_candidate'))
    if 'FROZEN_STRIKE_UNAVAILABLE_RESEARCH_FALLBACK' in snapshot.get('blockers',[]):
        result['shadow_candidate']=None
    p=snapshot.get('parameters') or {}
    result.update(status='SHADOW_CANDIDATE' if result['shadow_candidate'] else 'BLOCKED',trend_5m=p.get('trend_5m'),trend_15m=p.get('trend_15m'),observation_id=snapshot.get('observation_id'))
    result['blockers']=list(dict.fromkeys(result.get('blockers',[])+snapshot.get('blockers',[])))
    return result
