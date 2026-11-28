"""Offline strategy-to-premium mapping pilot. No execution authorization."""
from datetime import timedelta
from strategy_risk_r1 import number, stamp
from strategy_premium_r1 import quality, IST
from strategy_dynamic_r1 import replay
BUILD='R1-20261125-strategy20'

def select_contracts(rows, spot, side, expiry):
    if not number(spot) or spot<=0 or side not in ('CE','PE'): raise ValueError('invalid signal')
    valid={}
    for r in rows:
        if r.get('instrument_type')!=side or str(r.get('expiry'))!=str(expiry): continue
        k=r.get('instrument_key'); s=r.get('strike_price')
        if not isinstance(k,str) or not k.startswith('NSE_FO|') or not number(s) or s<=0: continue
        if s in valid and valid[s]!=r: raise ValueError('ambiguous strike')
        valid[s]=r
    if not valid: return {}
    atm=min(valid,key=lambda s:(abs(s-spot),s))
    lower=[s for s in valid if s<atm]; upper=[s for s in valid if s>atm]
    result={'ATM':valid[atm]}
    for label,choices in [('ITM',lower if side=='CE' else upper),('OTM',upper if side=='CE' else lower)]:
        if choices: result[label]=valid[min(choices,key=lambda s:abs(s-atm))]
    return result

def evaluate(signal, contract, rows, *, fees, slippage, min_premium, minimum=5, maximum=8, trailing=False):
    t=stamp(signal['timestamp']).astimezone(IST)
    if contract.get('instrument_type')!=signal['side'] or str(contract.get('expiry'))!=str(signal['expiry']): raise ValueError('contract mismatch')
    if not number(min_premium) or min_premium<=0: raise ValueError('premium floor required')
    bars,q=quality(rows,t.date())
    if not q['full_session']: return {'status':'QUALITY_BLOCKED','quality':q}
    # Use next minute after signal to avoid assuming instantaneous execution.
    entry=t+timedelta(minutes=1)
    # Levels use only bars completed at signal time; exclude intervening minute from ATR.
    prior=[b for b in bars if b[0]+timedelta(minutes=1)<=t]
    future=[b for b in bars if b[0]>=entry]
    if len(prior)<15 or not future or future[0][0]!=entry: return {'status':'ENTRY_OR_WARMUP_MISSING'}
    if future[0][1][0]<min_premium: return {'status':'LOW_PREMIUM'}
    from strategy_dynamic_r1 import levels
    try:
        plan=levels(prior,future[0][1][0]+slippage,minimum,maximum)
    except ValueError as exc:
        if str(exc)=='zero volatility':return {'status':'ZERO_VOLATILITY'}
        raise
    # Existing replay uses contiguous bars; remove the intervening minute from its
    # level history by evaluating exits directly using the frozen pre-signal plan.
    qty=contract.get('lot_size')
    if not all(number(x) for x in (qty,fees,slippage)) or qty<=0 or int(qty)!=qty or min(fees,slippage)<0: raise ValueError('invalid costs or lot')
    buy=future[0][1][0]+slippage; results=[]
    for target in plan['targets']:
        stop=plan['stop']; reason='END'; price=future[-1][1][3]; ambiguous=False
        for _,(o,h,l,c) in future:
            if l<=stop: reason='STOP'; price=min(o,stop); ambiguous=h>=target; break
            if h>=target: reason='TARGET'; price=target; break
            if trailing: stop=max(stop,c-(buy-plan['stop']))
        results.append(dict(target=target,reason=reason,ambiguous=ambiguous,net_pnl=(max(0,price-slippage)-buy)*qty-fees))
    return dict(status='SCENARIO_COMPLETE',entry=buy,plan=plan,results=results,quality=q,scenario_only=True,quote_replay_eligible=False)

def status():
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,mapping_pilot=True,archive_batch_integrated=True,settings_ui_integrated=False,live_dynamic_integration=False,historical_bid_ask='UNVERIFIED')
