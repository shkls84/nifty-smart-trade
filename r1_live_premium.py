"""Contract-bound, closed-bar research preview; never authorizes trades."""
from datetime import datetime, timedelta
from urllib.parse import quote
from r1_policy import premium_preview
from strategy24_r1 import confirmation
from strategy27_r1 import IST

async def collect(get_json, key, side, ask, now, anchors=()):
    if not isinstance(key,str) or not key.startswith('NSE_FO|') or not key[7:]:
        raise ValueError('INVALID_CONTRACT_KEY')
    payload=await get_json(f'/v3/historical-candle/intraday/{quote(key,safe="")}/minutes/1')
    rows=payload['data']['candles']; bars=[]
    for row in rows:
        stamp=datetime.fromisoformat(row[0].replace('Z','+00:00'))
        if stamp.tzinfo is None: raise ValueError('INVALID_BAR_TIME')
        if stamp+timedelta(minutes=1)<=now:
            bars.append((stamp,tuple(row[1:5])))
    bars.sort(key=lambda b:b[0])
    cutoff=now.astimezone(IST).replace(second=0,microsecond=0)
    start=cutoff.replace(hour=9,minute=15)
    bars=[(t.astimezone(IST),v) for t,v in bars if start<=t<cutoff]
    contiguous=[t for t,_ in bars]==[start+timedelta(minutes=i) for i in range(int((cutoff-start).total_seconds()/60))]
    # A latest-bar confirmation is observational only; the original event anchor is not yet certified.
    confirmed=bool(contiguous and confirmation(bars,cutoff-timedelta(minutes=1))==cutoff)
    verified=[]
    if contiguous and side=="PE":
        for event in anchors:
            t=datetime.fromisoformat(event["timestamp"])
            if event.get("side")==side and start<=t<cutoff and cutoff-t<=timedelta(minutes=10) and confirmation(bars,t)==cutoff:
                verified.append(event)
    return dict(premium_preview(side,ask,bars,now),premium_confirmation_observed=confirmed,confirmation_anchor_verified=bool(verified),confirmed_anchors=verified,as_of=cutoff.isoformat(),instrument_key=key,source='Upstox intraday REST',quote_provenance_verified=False)

    
