"""Frozen alternative research candidates; closed bars only, one signal per rule/day."""
from datetime import timedelta,time

def ema(xs,n):
    v=sum(xs[:n])/n
    for x in xs[n:]: v+=(x-v)*2/(n+1)
    return v

def aggregate(rows,n):
    groups={}
    for t,b in rows:
        k=t.replace(minute=t.minute-t.minute%n)
        groups.setdefault(k,[]).append((t,b))
    return [(k+timedelta(minutes=n),(v[0][1][0],max(x[1][1] for x in v),min(x[1][2] for x in v),v[-1][1][3])) for k,v in sorted(groups.items()) if len(v)==n and all(x[0]==k+timedelta(minutes=i) for i,x in enumerate(v))]

def signals(rows):
    five=aggregate(rows,5); fifteen=aggregate(rows,15); found={}
    for i,(t,b) in enumerate(five):
        if i<21 or not time(10,45)<=t.time()<=time(14,55): continue
        x=[v[1][3] for v in five[:i+1]]; y=[v[1][3] for v in fifteen if v[0]<=t]
        if len(y)<21: continue
        fast,slow=ema(x,9),ema(x,21); f15,s15=ema(y,9),ema(y,21)
        side='CE' if fast>slow and f15>s15 else 'PE' if fast<slow and f15<s15 else None
        if not side: continue
        prev=five[i-1][1]; history=[v[1] for v in five[i-14:i]]
        atr=sum(max(v[1]-v[2],abs(v[1]-five[j-1][1][3]),abs(v[2]-five[j-1][1][3])) for j,v in enumerate(history,i-14))/14
        pull=(prev[2]<=ema(x[:-1],9) and b[3]>fast and b[3]>b[0]) if side=='CE' else (prev[1]>=ema(x[:-1],9) and b[3]<fast and b[3]<b[0])
        breakout=(b[3]>max(v[1] for v in history[-5:])+0.1*atr) if side=='CE' else (b[3]<min(v[2] for v in history[-5:])-0.1*atr)
        for rule,ok in [('ema_pullback_v1',pull),('atr_breakout_v1',breakout)]:
            if ok and rule not in found: found[rule]=dict(timestamp=t.isoformat(),side=side,spot=b[3],rule=rule,rules=[rule],research_candidate=True)
    return list(found.values())
