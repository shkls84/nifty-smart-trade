"""Historical OHLC scenario research, not executable quote replay."""
from datetime import time, timedelta
from zoneinfo import ZoneInfo
from strategy_risk_r1 import number, stamp
BUILD='R1-20261124-strategy14'
IST=ZoneInfo('Asia/Kolkata')

def quality(rows, day):
    bars={}; invalid=outside=duplicates=0
    for row in rows:
        try:
            t=stamp(row[0]).astimezone(IST); o,h,l,c=row[1:5]
            if not all(number(x) and x>0 for x in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h or t.second or t.microsecond: raise ValueError()
        except (ValueError,TypeError,IndexError,AttributeError): invalid+=1; continue
        if t.date()!=day or not time(9,15)<=t.time()<time(15,30): outside+=1; continue
        if t in bars: duplicates+=1; continue
        bars[t]=(o,h,l,c)
    ordered=sorted(bars.items()); missing=375-len(ordered)
    return ordered,dict(raw_count=len(rows),accepted_count=len(ordered),outside_session=outside,invalid=invalid,duplicates=duplicates,missing_minutes=missing,full_session=missing==0 and invalid==0 and duplicates==0)

def scenario(bars, quantity=1, fees=0, slippage=0):
    if len(bars)<2 or not all(number(x) for x in (quantity,fees,slippage)) or quantity<=0 or int(quantity)!=quantity or min(fees,slippage)<0: raise ValueError('invalid scenario')
    for a,b in zip(bars,bars[1:]):
        if b[0]-a[0]!=timedelta(minutes=1): raise ValueError('gap')
    entry=bars[0][1][0]+slippage; results=[]
    for stop in (5,6,7,8):
        for target in (5,10,15):
            sl=entry*(1-stop/100); tp=entry*(1+target/100)
            reason='END'; price=bars[-1][1][3]; ambiguous=False
            for t,(o,h,l,c) in bars:
                if l<=sl:
                    reason='STOP'; price=min(o,sl); ambiguous=h>=tp; break
                if h>=tp:
                    reason='TARGET'; price=tp; break
            results.append(dict(stop_pct=stop,target_pct=target,reason=reason,ambiguous=ambiguous,net_pnl=(max(0,price-slippage)-entry)*quantity-fees))
    return results

async def probe(fetch,expiry,day):
    from urllib.parse import quote
    from datetime import date
    result=dict(build=BUILD,research_only=True,automatic_trading=False,decision='NO_TRADE',signal_ready=False,strategy_validated=False,quote_replay_eligible=False,scenario_only=True)
    if day>expiry or expiry>=date.today(): return dict(result,status='INVALID_DATE')
    try:
        data=await fetch('/v2/expired-instruments/option/contract',{'instrument_key':'NSE_INDEX|Nifty 50','expiry_date':expiry.isoformat()})
        keys=[r['instrument_key'] for r in data.get('data',[]) if isinstance(r,dict) and isinstance(r.get('instrument_key'),str)]
        if not keys: return dict(result,status='NO_CONTRACTS')
        key=keys[0]; response=await fetch(f'/v2/expired-instruments/historical-candle/{quote(key,safe="")}/1minute/{day.isoformat()}/{day.isoformat()}')
        bars,q=quality((response.get('data') or {}).get('candles') or [],day)
        return dict(result,status='QUALITY_PASS' if q['full_session'] else 'QUALITY_BLOCKED',contract_key=key,quality=q,scenario_results=scenario(bars) if q['full_session'] else [],scenario_basis='first session open, one unit, zero costs; not strategy entry or executable PnL')
    except Exception as exc: return dict(result,status='PROBE_FAILED',error_type=type(exc).__name__)
