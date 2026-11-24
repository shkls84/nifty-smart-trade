"""Fixed shape rules for exploratory index research, not execution."""
from datetime import timedelta
from indicators import patterns

RULES=('pattern_any','pattern_both','engulfing','hammer_shooting','star','doji_break','inside_break','level_break','false_break','atr_strict')

def shapes(bars, minutes):
    # Multi-bar patterns must not bridge overnight or missing candles.
    rows=[]
    for i in range(len(bars)-1,max(-1,len(bars)-22),-1):
        if rows and bars[i+1][0]-bars[i][0]!=timedelta(minutes=minutes): break
        rows.insert(0,bars[i][1])
    if not rows: return set(),set()
    o,h,l,c=(float(rows[-1][k]) for k in ('open','high','low','close'))
    span=h-l; up=set(); down=set()
    if span<=0: return up,down
    body=abs(c-o); lower=min(o,c)-l; upper=h-max(o,c)
    p=patterns(rows)
    if 'BULLISH_ENGULFING' in p: up.add('engulfing')
    if 'BEARISH_ENGULFING' in p: down.add('engulfing')
    if lower>=2*max(body,.01*span) and upper<=.2*span: up.add('hammer_shooting')
    if upper>=2*max(body,.01*span) and lower<=.2*span: down.add('hammer_shooting')
    if len(rows)>=3:
        a,b=rows[-3:-1]; ao,ac,ah,al=map(float,(a['open'],a['close'],a['high'],a['low'])); bo,bc,bh,bl=map(float,(b['open'],b['close'],b['high'],b['low']))
        if ah>al and abs(ac-ao)>=.5*(ah-al) and abs(bc-bo)<=.3*abs(ac-ao):
            if ac<ao and c>o and c>(ao+ac)/2: up.add('star')
            if ac>ao and c<o and c<(ao+ac)/2: down.add('star')
        if bh>bl and abs(bc-bo)<=.1*(bh-bl):
            if c>bh: up.add('doji_break')
            if c<bl: down.add('doji_break')
        if bh<float(a['high']) and bl>float(a['low']):
            if c>float(a['high']): up.add('inside_break')
            if c<float(a['low']): down.add('inside_break')
    if len(rows)>=21:
        hi=max(float(r['high']) for r in rows[-21:-1]); lo=min(float(r['low']) for r in rows[-21:-1])
        if c>hi: up.add('level_break')
        if c<lo: down.add('level_break')
        if l<lo<c: up.add('false_break')
        if h>hi>c: down.add('false_break')
    return up,down

def selections(f,s,side,aa,bb):
    x=shapes(f,5)[0 if side==1 else 1]; y=shapes(s,15)[0 if side==1 else 1]
    candle=set(RULES[2:7]); result={k:k in x for k in RULES[2:-1]}
    result.update(pattern_any=bool(x&candle),pattern_both=bool(x&candle and y&candle),atr_strict=all(.0008<=a['atr14']/a['last_close']<=.003 for a in (aa,bb)))
    return result
