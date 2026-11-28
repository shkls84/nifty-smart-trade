"""Frozen policy holdout gate. Uploaded scenarios are not independently authenticated."""
from datetime import datetime,date
from strategy27_r1 import IST,HASH
import math
BUILD='R1-20261128-strategy28-holdout1'
CUTOFF=date(2026,11,23)
POLICY='first eligible signal per IST day; ITM T3 CE 7% PE 8%; after or at 10:45'
def run(data):
    if data.get('dataset_hash')==HASH: raise ValueError('TRAINING_DATASET_REJECTED')
    if data.get('build')!='R1-20261128-strategy26-warmup1' or data.get('complete') is not True or data.get('research_only') is not True or data.get('automatic_trading') is not False: raise ValueError('INVALID_SOURCE')
    rows=data['records']; h=data['dataset_hash']
    if not isinstance(h,str) or len(h)!=64 or any(c not in '0123456789abcdef' for c in h): raise ValueError('INVALID_HASH')
    if not rows or len(rows)!=data.get('total') or len(rows)!=data.get('processed'): raise ValueError('INCOMPLETE_REPORT')
    seen=set(); dates=[]
    for i,r in enumerate(rows):
        if r.get('offset')!=i or r.get('dataset_hash')!=h or r.get('status')!='RESEARCH_BATCH' or r.get('build')!=data['build']: raise ValueError('INVALID_RECORD')
        e=r['event']; t=datetime.fromisoformat(e['timestamp'])
        if t.tzinfo is None: raise ValueError('TIMEZONE_REQUIRED')
        d=t.astimezone(IST).date(); dates.append(d)
        if d<=CUTOFF: raise ValueError('TRAINING_PERIOD_OVERLAP')
        k=(t,e['side'])
        if k in seen: raise ValueError('DUPLICATE_EVENT')
        seen.add(k)
    return evaluate(rows,h,dates)
def evaluate(rows,h,dates):
    from collections import Counter
    trades=[]; days=set(); skipped=Counter()
    for r in sorted(rows,key=lambda r:(datetime.fromisoformat(r['event']['timestamp']),r['offset'])):
        e=r['event']; t=datetime.fromisoformat(e['timestamp']).astimezone(IST); side=e['side']; day=t.date().isoformat()
        if side not in ('CE','PE'): raise ValueError('INVALID_SIDE')
        if t.hour*60+t.minute<645: skipped['TIME_FILTER']+=1; continue
        items=[i for i in r['results'] if i['moneyness']=='ITM']
        if len(items)>1: raise ValueError('DUPLICATE_ITM')
        if not items: skipped['NO_ITM']+=1; continue
        v=items[0]['variants']['same_session_7' if side=='CE' else 'same_session_8']
        if v['status']!='SCENARIO_COMPLETE': skipped[v['status']]+=1; continue
        x=v['results'][2]; p=x['net_pnl']
        if isinstance(p,bool) or not isinstance(p,(int,float)) or not math.isfinite(p): raise ValueError('INVALID_PNL')
        if day in days: skipped['DAILY_LIMIT']+=1; continue
        days.add(day); trades.append(dict(day=day,timestamp=e['timestamp'],side=side,pnl=p,ambiguous=bool(x['ambiguous'])))
    def stats(cost):
        equity=peak=dd=0; wins=0
        for t in trades:
            p=t['pnl']-cost; equity+=p; wins+=p>0; peak=max(peak,equity); dd=max(dd,peak-equity)
        return dict(trades=len(trades),wins=wins,net_pnl=round(equity,2),max_drawdown=round(dd,2))
    return dict(build=BUILD,dataset_hash=h,policy=POLICY,first_day=str(min(dates)),last_day=str(max(dates)),events=len(rows),trades=trades,skipped=dict(skipped),metrics={str(c):stats(c) for c in (0,100,200)},research_only=True,automatic_trading=False,decision='NO_TRADE',independent_validation=False,portfolio_simulation=False,source_authenticated=False,status='HOLDOUT_SCENARIO_ONLY')
