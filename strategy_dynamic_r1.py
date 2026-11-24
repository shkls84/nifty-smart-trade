"""Research-only dynamic premium levels from completed pre-signal bars."""
from datetime import timedelta
from strategy_risk_r1 import number
BUILD='R1-20261124-strategy15'

def levels(history, entry, minimum=5, maximum=8, tick=.05):
    if not all(number(x) for x in (entry,minimum,maximum,tick)) or not 0<minimum<=maximum<100 or entry<=0 or tick<=0 or len(history)<15: raise ValueError('invalid inputs or insufficient history')
    ranges=[max(b[1][1]-b[1][2],abs(b[1][1]-a[1][3]),abs(b[1][2]-a[1][3])) for a,b in zip(history[-15:-1],history[-14:])]
    atr=sum(ranges)/14
    if atr<=0: raise ValueError('zero volatility')
    risk_pct=max(minimum,min(maximum,100*atr/entry))
    risk=entry*risk_pct/100
    step=max(atr,risk,tick)
    resistance=max(b[1][1] for b in history[-15:])
    first=max(entry+step,resistance)
    return dict(stop_pct=risk_pct,stop=entry-risk,targets=[first,first+step,first+2*step],atr=atr,method='experimental prior premium ATR and resistance; no fixed percentage targets')

def replay(bars, signal, quantity, fees, slippage, minimum=5, maximum=8, trailing=False):
    if not all(number(x) for x in (quantity,fees,slippage)) or quantity<=0 or int(quantity)!=quantity or min(fees,slippage)<0: raise ValueError('invalid costs')
    if any(b[0]-a[0]!=timedelta(minutes=1) for a,b in zip(bars,bars[1:])): raise ValueError('noncontiguous bars')
    prior=[b for b in bars if b[0]+timedelta(minutes=1)<=signal]
    future=[b for b in bars if b[0]>=signal]
    if not future or future[0][0]!=signal: raise ValueError('entry candle missing')
    entry=future[0][1][0]+slippage
    plan=levels(prior,entry,minimum,maximum)
    results=[]
    for target in plan['targets']:
        stop=plan['stop']; reason='END'; price=future[-1][1][3]; ambiguous=False
        for t,(o,h,l,c) in future:
            if l<=stop:
                reason='STOP'; price=min(o,stop); ambiguous=h>=target; break
            if h>=target:
                reason='TARGET'; price=target; break
            if trailing: stop=max(stop,c-(entry-plan['stop']))
        results.append(dict(target=target,reason=reason,ambiguous=ambiguous,net_pnl=(max(0,price-slippage)-entry)*quantity-fees))
    return dict(entry=entry,plan=plan,results=results,scenario_only=True,quote_replay_eligible=False)

def status():
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,dynamic_target_model='EXPERIMENTAL_PREMIUM_ATR_RESISTANCE',fixed_target_percentages=False,default_stop_range=[5,8],configurable_replay_stop=True,optional_replay_trailing=True,settings_ui_integrated=False,historical_signal_mapping='PENDING',historical_bid_ask='UNVERIFIED')
