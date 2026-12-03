"""Offline development-only portfolio audit; never emits trade instructions."""
from datetime import datetime,date,timedelta
from collections import Counter
from math import isfinite
BUILD='R1-build39-portfolio-audit'
RULES=('engulfing_breakout_ce','engulfing_ema_pe','engulfing_strict_atr')
def audit(reports):
    days={}
    for report in reports:
        if report.get('state')!='COMPLETE' or report.get('build')!='R1-build38-bulk5': raise ValueError('Invalid report')
        for d in report['days']:
            if d['day'] in days: raise ValueError('Duplicate day')
            if d['status'] not in ('DAY_COMPLETE','CALENDAR_EXCLUDED'): raise ValueError('Incomplete day')
            days[d['day']]=d
    start=date(2026,7,21); end=date(2026,11,23)
    if set(days)!={(start+timedelta(days=i)).isoformat() for i in range((end-start).days+1)}: raise ValueError('Coverage mismatch')
    def run(warmup,sl,target,extra):
        trades=[]; blocked=Counter()
        for day,d in sorted(days.items()):
            candidates=[]
            for r in d.get('records',[]):
                e=r['event']; rule=e['rule']
                if rule not in RULES: continue
                t=datetime.fromisoformat(e['timestamp']);
                if t.tzinfo is None: raise ValueError('Missing timezone')
                key=warmup+'_'+(str(7 if e['side']=='CE' else 8) if sl=='fixed' else str(sl))
                for contract in r['results']:
                    if contract['moneyness']!='ITM': continue
                    v=contract['variants'].get(key,{})
                    if v.get('status')!='SCENARIO_COMPLETE': blocked[v.get('status','MISSING')]+=1; continue
                    if not v.get('quality',{}).get('full_session'): raise ValueError('Incomplete candles')
                    result=v['results'][target-1]; pnl=float(result['net_pnl'])-extra
                    if not isfinite(pnl): raise ValueError('Invalid pnl')
                    candidates.append((t,RULES.index(rule),contract['contract'],pnl,rule,result['reason'],bool(result.get('ambiguous'))))
            if candidates:
                t,_,contract,pnl,rule,reason,ambiguous=min(candidates)
                trades.append(dict(day=day,timestamp=t.isoformat(),contract=contract,pnl=pnl,rule=rule,reason=reason,ambiguous=ambiguous))
        p=[t['pnl'] for t in trades]; equity=peak=dd=0
        for x in p: equity+=x; peak=max(peak,equity); dd=max(dd,peak-equity)
        wins=sum(x>0 for x in p); loss=-sum(x for x in p if x<0)
        return dict(warmup=warmup,sl=sl,target=target,extra_cost=extra,trades=len(p),wins=wins,net=round(sum(p),2),drawdown=round(dd,2),profit_factor=round(sum(x for x in p if x>0)/loss,3) if loss else None,win_rate=round(100*wins/len(p),2) if p else None,ambiguous=sum(t['ambiguous'] for t in trades),ledger=trades,blocked=dict(blocked))
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',holdout_eligible=False,days=len(days),sessions=sum(d['status']=='DAY_COMPLETE' for d in days.values()),events=sum(len(d.get('records',[])) for d in days.values()),results=[run(w,s,t,c) for w in ('same_session','multi_session') for s in ('fixed',5,6,7,8,'dynamic') for t in (1,2,3) for c in (0,100,200)])
