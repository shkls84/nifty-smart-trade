"""Research-only ordered quote replay. No broker orders or claimed fills."""
from datetime import datetime, timezone
import math
BUILD='R1-20261124-strategy12'

def number(v):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)

def stamp(v):
    t=datetime.fromisoformat(v.replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('timezone required')
    return t.astimezone(timezone.utc)

def replay(quotes, quantity, fees, slippage=0, max_gap_seconds=60):
    if not all(number(x) for x in (quantity,fees,slippage,max_gap_seconds)) or quantity<=0 or int(quantity)!=quantity or fees<0 or slippage<0 or max_gap_seconds<=0: raise ValueError('invalid costs or quantity')
    if len(quotes)<2: raise ValueError('two quotes required')
    key=quotes[0]['instrument_key']; previous=None
    if not isinstance(key,str) or not key.startswith('NSE_FO|'): raise ValueError('option key required')
    for q in quotes:
        t=stamp(q['timestamp']); bid=q['bid']; ask=q['ask']
        if q['instrument_key']!=key or not all(number(x) for x in (bid,ask)) or not 0<bid<=ask: raise ValueError('invalid quote')
        if previous is not None and not 0<(t-previous).total_seconds()<=max_gap_seconds: raise ValueError('unordered or missing quote evidence')
        previous=t
    entry=quotes[0]['ask']+slippage
    results=[]
    for stop in (5,6,7,8):
        for target in (5,10,15):
            reason='END_OF_SAMPLE'; exit_quote=quotes[-1]
            for q in quotes[1:]:
                if q['bid']<=entry*(1-stop/100): reason='STOP'; exit_quote=q; break
                if q['bid']>=entry*(1+target/100): reason='TARGET'; exit_quote=q; break
            exit_price=max(0,exit_quote['bid']-slippage)
            results.append(dict(stop_pct=stop,target_pct=target,reason=reason,exit_timestamp=exit_quote['timestamp'],entry=entry,exit=exit_price,net_pnl=(exit_price-entry)*quantity-fees))
    return dict(build=BUILD,scenario_only=True,validated=False,instrument_key=key,results=results)

def status():
    return dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,ordered_replay_implemented=True,stop_candidates=[5,6,7,8],illustrative_target_candidates=[5,10,15],historical_bid_ask_availability='UNVERIFIED',prospective_collection='NOT_INTEGRATED',confidence_calibrated=False,major_move_alert_enabled=False,blockers=['HISTORICAL_BID_ASK_UNVERIFIED','PROSPECTIVE_EVIDENCE_MISSING','LIVE_QUOTE_CERTIFICATION_PENDING'])
