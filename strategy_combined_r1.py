"""Exploratory combined index rules; no execution or calibrated probabilities."""
import math
RULES=('engulfing_breakout_ce','engulfing_ema_pe','engulfing_momentum','engulfing_strict_atr','regime_combined')
BUILD='R1-20261124-strategy11'
def select(side, regime, flags, patterns):
    e=patterns['engulfing']; ce=side==1 and regime=='bullish'; pe=side==-1 and regime=='bearish'
    return dict(engulfing_breakout_ce=ce and e and flags['breakout'],engulfing_ema_pe=pe and e and flags['ema'],engulfing_momentum=(ce or pe) and e and flags['rsi'] and flags['macd'],engulfing_strict_atr=(ce or pe) and e and patterns['atr_strict'],regime_combined=e and ((ce and flags['breakout']) or (pe and flags['ema'])) )
def report(events, days, split, summarize):
    def summary(rows): return summarize(rows,RULES)
    return {'build':BUILD,'exploratory_only':True,'prior_holdout_seen':True,'prospective_validation_required':True,'all':summary(events),'development':summary(e for e in events if not split or e[0]<split),'holdout':summary(e for e in events if split and e[0]>=split),'side':{name:summary(e for e in events if e[1]==side) for name,side in [('CE',1),('PE',-1)]},'walk_forward':[{'start':str(days[i]),'end':str(days[i+9]),'evaluation':summary(e for e in events if e[0] in set(days[i:i+10]))} for i in range(30,len(days)-9,10)]}
def evidence_report(rows):
    # Score is an ordinal count, never a probability. Major move definition is fixed exploratory 1 ATR.
    buckets={str(i):{'n':0,'correct':0} for i in range(6)}; tp=fp=fn=tn=0
    for score, change, predicted, actual in rows:
        b=buckets[str(score)]; b['n']+=1; b['correct']+=int(change>0)
        if predicted and actual: tp+=1
        elif predicted: fp+=1
        elif actual: fn+=1
        else: tn+=1
    for b in buckets.values(): b['observed_hit_rate']=b['correct']/b['n'] if b['n'] else None
    return {'confidence_calibrated':False,'score_definition':'count of five aligned indicator flags; not probability','score_buckets':buckets,'major_move_validated':False,'major_move_scope':'aligned trend observations only; next signed index move >= prior 5m ATR; alert proxy strict ATR and engulfing','major_move':dict(tp=tp,fp=fp,fn=fn,tn=tn,precision=tp/(tp+fp) if tp+fp else None,recall=tp/(tp+fn) if tp+fn else None)}
def risk_scenario(entry, exit_bid, quantity, fees, slippage_per_unit=0):
    vals=(entry,exit_bid,quantity,fees,slippage_per_unit)
    if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in vals) or entry<=0 or exit_bid<0 or quantity<=0 or fees<0 or slippage_per_unit<0: raise ValueError('invalid scenario')
    return {'net_scenario_pnl':(exit_bid-entry-slippage_per_unit)*quantity-fees,'stop_levels':{str(p):entry*(1-p/100) for p in (5,6,7,8)},'illustrative_targets': [entry*(1+p/100) for p in (5,10,15)],'validated':False}
def risk_status():
    return {'status':'BLOCKED_NO_HISTORICAL_OPTION_QUOTES','historical_quote_availability':'UNVERIFIED','stop_loss_validated':False,'targets_validated':False,'costs_validated':False,'scenario_only':True,'required':['timestamped contract-specific bid/ask','expiry and strike identity','lot size','fees and slippage','ordered exit observations']}
