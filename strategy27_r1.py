"""Conservative daily scenario selection; not execution or portfolio certification."""
from datetime import datetime, timezone, timedelta
from collections import Counter
import math
BUILD='R1-20261128-strategy27-risk1'
HASH='4933ca8ee284006256f2e8736b8b85f474d919daad7e2e9434cce1844bd9ee69'
IST=timezone(timedelta(hours=5,minutes=30))
def run(data):
    if not isinstance(data,dict) or data.get('build')!='R1-20261128-strategy26-warmup1' or data.get('dataset_hash')!=HASH or data.get('complete') is not True or data.get('research_only') is not True or data.get('automatic_trading') is not False: raise ValueError('Invalid source report')
    rows=data['records']
    if len(rows)!=181 or data.get('total')!=181 or any(r.get('offset')!=i or r.get('dataset_hash')!=HASH for i,r in enumerate(rows)): raise ValueError('Incomplete source records')
    ordered=sorted(rows,key=lambda r:(datetime.fromisoformat(r['event']['timestamp']),r['offset']))
    trades=[]; days=set(); skipped=Counter()
    for r in ordered:
        e=r['event']; t=datetime.fromisoformat(e['timestamp']).astimezone(IST); side=e['side']; day=t.date().isoformat()
        if side not in ('CE','PE') or r['split'] not in ('earlier','later'): raise ValueError('Invalid event')
        if t.hour*60+t.minute<645: skipped['TIME_FILTER']+=1; continue
        items=[i for i in r['results'] if i['moneyness']=='ITM']
        if len(items)>1: raise ValueError('Duplicate ITM')
        if not items: skipped['NO_ITM']+=1; continue
        v=items[0]['variants']['same_session_7' if side=='CE' else 'same_session_8']
        if v['status']!='SCENARIO_COMPLETE': skipped[v['status']]+=1; continue
        x=v['results'][2]; p=x['net_pnl']
        if not isinstance(p,(int,float)) or isinstance(p,bool) or not math.isfinite(p): raise ValueError('Invalid P&L')
        if day in days: skipped['DAILY_LIMIT']+=1; continue
        days.add(day); trades.append(dict(day=day,timestamp=e['timestamp'],side=side,split=r['split'],pnl=p,ambiguous=bool(x['ambiguous'])))
    def stats(ts,cost):
        equity=peak=dd=0; wins=0
        for t in ts:
            p=t['pnl']-cost; equity+=p; wins+=p>0; peak=max(peak,equity); dd=max(dd,peak-equity)
        return dict(trades=len(ts),wins=wins,net_pnl=round(equity,2),max_drawdown=round(dd,2))
    return dict(build=BUILD,dataset_hash=HASH,research_only=True,automatic_trading=False,decision='NO_TRADE',portfolio_simulation=False,independent_validation=False,policy='first eligible signal per IST day; ITM T3 CE 7% PE 8%; after or at 10:45',skipped=dict(skipped),trades=trades,metrics={s:{str(c):stats([t for t in trades if s=='all' or t['split']==s],c) for c in (0,100,200)} for s in ('all','earlier','later')})
