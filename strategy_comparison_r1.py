"""Fixed experimental rules, chronological holdout, index-only research."""
from datetime import timedelta
from zoneinfo import ZoneInfo
from strategy_research_r1 import _bars, _direction, _confirmed
from indicators import analyze
from strategy_patterns_r1 import RULES as PATTERN_RULES, selections
from strategy_combined_r1 import select as combined_select, report as combined_report, evidence_report, risk_status
BUILD='R1-20261124-strategy7'
RULES=('baseline','indicator_filter','ema','rsi','macd','atr','breakout','weighted')
IST=ZoneInfo('Asia/Kolkata')
def flags(rows, side, a):
    e9,e21,e50,r,h,atr=(a[k] for k in ('ema9','ema21','ema50','rsi14','macd_histogram','atr14'))
    c=float(rows[-1]['close']); prev=rows[-21:-1]
    return {'ema': e9>e21>e50 if side==1 else e9<e21<e50,
            'rsi': 50<r<75 if side==1 else 25<r<50,
            'macd': side*h>0,
            'atr': 0.0003<=atr/c<=0.005,
            'breakout': c>max(float(x['high']) for x in prev) if side==1 else c<min(float(x['low']) for x in prev)}
def blank(): return {'observations':0,'correct':0,'wrong':0,'flat':0,'signed_index_points':0.0,'peak_index_points':0.0,'max_drawdown_index_points':0.0}
def summarize(events, rules=RULES):
    out={r:blank() for r in rules}
    for day,side,regime,rule,change in events:
        d=out[rule]; d['observations']+=1; d['correct' if change>0 else 'wrong' if change<0 else 'flat']+=1
        d['signed_index_points']+=change
        d['peak_index_points']=max(d['peak_index_points'],d['signed_index_points'])
        d['max_drawdown_index_points']=max(d['max_drawdown_index_points'],d['peak_index_points']-d['signed_index_points'])
    for d in out.values():
        n=d['observations']; d['directional_hit_rate']=d['correct']/n if n else None
        d['mean_signed_index_points']=d['signed_index_points']/n if n else None
    return out

def advanced(events,days):
    windows=[]
    for i in range(30,len(days)-9,10):
        train=set(days[i-30:i]); test=set(days[i:i+10])
        windows.append({'development_start':str(days[i-30]),'development_end':str(days[i-1]),'evaluation_start':str(days[i]),'evaluation_end':str(days[i+9]),'development':summarize(e for e in events if e[0] in train),'evaluation':summarize(e for e in events if e[0] in test)})
    return {'walk_forward_fixed_rules':windows,'side':{name:summarize(e for e in events if e[1]==side) for name,side in [('CE',1),('PE',-1)]},'prior_15m_regime':{r:summarize(e for e in events if e[2]==r) for r in ('bullish','bearish','sideways')},'session_baseline':{str(d):summarize(e for e in events if e[0]==d)['baseline'] for d in days},'options_backtest_status':'BLOCKED_NO_HISTORICAL_OPTION_QUOTES','confidence_calibrated':False,'major_move_validated':False,'regime_method':'Prior completed 15m close versus EMA50, within 0.25 ATR classified sideways; descriptive only.'}

def event_at(mtf, cutoff):
    """Causal frozen combined-rule event; never consumes the next bar."""
    if cutoff.tzinfo is None: raise ValueError('Timezone required')
    frames=mtf.get('timeframes',{})
    f=[x for x in _bars(frames.get('5',{}).get('candles',[]),5) if x[0]+timedelta(minutes=5)<=cutoff]
    s=[x for x in _bars(frames.get('15',{}).get('candles',[]),15) if x[0]+timedelta(minutes=15)<=cutoff]
    if len(f)<50 or len(s)<50 or f[-1][0]+timedelta(minutes=5)!=cutoff or cutoff-(s[-1][0]+timedelta(minutes=15))>=timedelta(minutes=15): return []
    a=[r for _,r in f[-250:]]; b=[r for _,r in s[-250:]]
    side=_direction(a)
    if not side or side!=_direction(b): return []
    aa,bb=analyze(a),analyze(b); x,y=flags(a,side,aa),flags(b,side,bb)
    both={k:x[k] and y[k] for k in x}
    delta=float(b[-1]['close'])-bb['ema50']; regime='sideways' if abs(delta)<=.25*bb['atr14'] else 'bullish' if delta>0 else 'bearish'
    patterns=selections(f[-21:],s[-21:],side,aa,bb)
    return [dict(timestamp=cutoff.isoformat(),side='CE' if side==1 else 'PE',spot=float(a[-1]['close']),rule=rule) for rule,ok in combined_select(side,regime,both,patterns).items() if ok]

def compare(mtf):
    frames=mtf.get('timeframes',{}); f=_bars(frames.get('5',{}).get('candles',[]),5); s=_bars(frames.get('15',{}).get('candles',[]),15)
    days=sorted({t.astimezone(IST).date() for t,_ in f}); split=days[max(1,int(len(days)*.7))] if len(days)>1 else None
    stats={k:{r:blank() for r in RULES} for k in ('all','development','holdout')}; j=0; events=[]; pattern_events=[]; combined_events=[]; evidence=[]; signal_events=[]
    # Fixed rules; bounded indicator history, no fitting on holdout.
    for i in range(49,len(f)-1):
        t,row=f[i]; nt,nxt=f[i+1]; cutoff=t+timedelta(minutes=5)
        while j<len(s) and s[j][0]+timedelta(minutes=15)<=cutoff: j+=1
        if j<50 or nt!=cutoff or cutoff-(s[j-1][0]+timedelta(minutes=15))>=timedelta(minutes=15): continue
        if t.astimezone(IST).date()!=nt.astimezone(IST).date(): continue
        a=[r for _,r in f[max(0,i-249):i+1]]; b=[r for _,r in s[max(0,j-250):j]]
        side=_direction(a)
        if not side or side!=_direction(b): continue
        aa,bb=analyze(a),analyze(b); x,y=flags(a,side,aa),flags(b,side,bb); both={k:x[k] and y[k] for k in x}
        selected={'baseline':True,'indicator_filter':_confirmed(a,side) and _confirmed(b,side),**both,'weighted':sum(both.values())>=3}
        change=side*(float(nxt['close'])-float(nxt['open']))
        partition='holdout' if split and t.astimezone(IST).date()>=split else 'development'
        delta=float(b[-1]['close'])-bb['ema50']; regime='sideways' if abs(delta)<=.25*bb['atr14'] else 'bullish' if delta>0 else 'bearish'
        patterns=selections(f[max(0,i-20):i+1],s[max(0,j-21):j],side,aa,bb)
        for rule,ok in combined_select(side,regime,both,patterns).items():
            if ok:
                combined_events.append((t.astimezone(IST).date(),side,regime,rule,change))
                signal_events.append(dict(timestamp=cutoff.isoformat(),side="CE" if side==1 else "PE",spot=float(row["close"]),rule=rule))
        evidence.append((sum(both.values()),change,patterns["atr_strict"] and patterns["engulfing"],change>=aa["atr14"]))
        for rule,ok in patterns.items():
            if ok: pattern_events.append((t.astimezone(IST).date(),side,regime,rule,change))
        for rule,ok in selected.items():
            if not ok: continue
            events.append((t.astimezone(IST).date(),side,regime,rule,change))
            for part in ('all',partition):
                d=stats[part][rule]; d['observations']+=1; d['correct' if change>0 else 'wrong' if change<0 else 'flat']+=1; d['signed_index_points']+=change
                d['peak_index_points']=max(d['peak_index_points'],d['signed_index_points'])
                d['max_drawdown_index_points']=max(d['max_drawdown_index_points'],d['peak_index_points']-d['signed_index_points'])
    for part in stats.values():
        for d in part.values():
            d['directional_hit_rate']=d['correct']/d['observations'] if d['observations'] else None
            d['mean_signed_index_points']=d['signed_index_points']/d['observations'] if d['observations'] else None
    pattern_report={'build':'R1-20261124-strategy10','exploratory_only':True,'all':summarize(pattern_events,PATTERN_RULES),'development':summarize((e for e in pattern_events if not split or e[0]<split),PATTERN_RULES),'holdout':summarize((e for e in pattern_events if split and e[0]>=split),PATTERN_RULES),'side':{name:summarize((e for e in pattern_events if e[1]==side),PATTERN_RULES) for name,side in [('CE',1),('PE',-1)]},'atr_baseline_identical_counts':stats['all']['atr']['observations']==stats['all']['baseline']['observations'],'prospective_validation_required':True,'options_risk_validation':'BLOCKED_NO_HISTORICAL_OPTION_QUOTES'}
    return {'historical_signal_events':signal_events,'combined_research':combined_report(combined_events,days,split,summarize),'evidence_research':evidence_report(evidence),'options_risk_research':risk_status(),'pattern_research':pattern_report,'strategy_build':BUILD,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','signal_ready':False,'strategy_validated':False,'advanced_research':advanced(events,days),'comparison':stats['all'],'development':stats['development'],'holdout':stats['holdout'],'observed_session_dates':len(days),'holdout_start':str(split) if split else None,'historical_source_reconciled':mtf.get('independently_reconciled') is True,'minimum_research_sessions':60,'sample_target_met':len(days)>=60,'method':'Fixed rules; chronological 70/30 session split; up to 250 prior bars per indicator; next contiguous 5m index open-to-close; no options PnL or costs; holdout not used for rule selection.'}
