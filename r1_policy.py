"""Shared frozen research policy; no live authorization."""
from datetime import datetime
from strategy27_r1 import IST
from strategy_dynamic_r1 import levels
from math import isfinite

def stop_pct(side):
    if side not in ('CE','PE'): raise ValueError('INVALID_SIDE')
    return 7 if side=='CE' else 8

def itm_strike(strikes,spot,side):
    stop_pct(side)
    if not isinstance(spot,(int,float)) or isinstance(spot,bool) or not isfinite(spot) or spot<=0: raise ValueError('INVALID_SPOT')
    s=sorted(set(strikes))
    if not s:return None
    atm=min(s,key=lambda x:(abs(x-spot),x))
    choices=[x for x in s if (x<atm if side=='CE' else x>atm)]
    return min(choices,key=lambda x:abs(x-atm)) if choices else None

def research_levels(side,ask,history):
    pct=stop_pct(side)
    return levels(history,ask,pct,pct)

def observation(side,spot,strikes,now):
    if not isinstance(now,datetime) or now.tzinfo is None: raise ValueError('TIMEZONE_REQUIRED')
    t=now.astimezone(IST); minute=t.hour*60+t.minute
    return dict(policy='FROZEN_R1',side=side,strike=itm_strike(strikes,spot,side),stop_pct=stop_pct(side),time_filter=645<=minute<930,targets=None,decision='NO_TRADE',research_only=True,automatic_trading=False,blockers=['LIVE_FROZEN_TRIGGER_NOT_CERTIFIED','PREMIUM_HISTORY_NOT_CERTIFIED','DAILY_LIMIT_NOT_CERTIFIED'])

def premium_preview(side, ask, history, as_of):
    """Research preview from 15 contiguous, closed, same-session premium bars."""
    from datetime import timedelta, time
    if not isinstance(as_of, datetime) or as_of.tzinfo is None:
        raise ValueError('TIMEZONE_REQUIRED')
    if len(history)<15: raise ValueError('INSUFFICIENT_PREMIUM_HISTORY')
    bars=history[-15:]; now=as_of.astimezone(IST)
    previous=None
    for stamp, values in bars:
        if not isinstance(stamp,datetime) or stamp.tzinfo is None: raise ValueError('INVALID_BAR_TIME')
        t=stamp.astimezone(IST)
        if t.date()!=now.date() or not time(9,15)<=t.time()<time(15,30) or t.second or t.microsecond or t+timedelta(minutes=1)>now: raise ValueError('INVALID_BAR_TIME')
        if previous is not None and t-previous!=timedelta(minutes=1): raise ValueError('PREMIUM_HISTORY_GAP')
        previous=t
        if len(values)!=4 or not all(isinstance(v,(int,float)) and not isinstance(v,bool) and isfinite(v) and v>0 for v in values): raise ValueError('INVALID_OHLC')
        o,h,l,c=values
        if not l<=min(o,c)<=max(o,c)<=h: raise ValueError('INVALID_OHLC')
    if now-previous>=timedelta(minutes=2): raise ValueError('STALE_PREMIUM_HISTORY')
    return dict(research_levels(side,ask,bars),research_only=True,decision='NO_TRADE',signal_ready=False)
