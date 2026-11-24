"""Experimental index-only walk-forward comparison; never authorizes options trades."""
from datetime import datetime, timedelta
from math import isfinite
from indicators import analyze

BUILD = 'R1-20261124-strategy3'

def _bars(rows, minutes):
    out = []
    for row in rows:
        t = datetime.fromisoformat(row['timestamp'].replace('Z', '+00:00'))
        if t.tzinfo is None or (out and t <= out[-1][0]):
            raise ValueError('Invalid candle chronology')
        o,h,l,c = [float(row[k]) for k in ('open','high','low','close')]
        if not all(isfinite(v) and v > 0 for v in (o,h,l,c)) or not l <= min(o,c) <= max(o,c) <= h:
            raise ValueError('Invalid OHLC')
        out.append((t, row))
    return out

def _direction(rows):
    a,b = float(rows[-3]['close']),float(rows[-1]['close'])
    return 1 if b>a else -1 if b<a else 0

def _confirmed(rows, side):
    a = analyze(rows)
    e9,e21,e50,r,h,atr = [a[k] for k in ('ema9','ema21','ema50','rsi14','macd_histogram','atr14')]
    if any(v is None or not isfinite(v) for v in (e9,e21,e50,r,h,atr)) or atr <= 0:
        return False
    return (e9>e21>e50 and 50<r<75 and h>0) if side==1 else (e9<e21<e50 and 25<r<50 and h<0)

def compare(mtf):
    frames=mtf.get('timeframes',{})
    f=_bars(frames.get('5',{}).get('candles',[]),5)
    s=_bars(frames.get('15',{}).get('candles',[]),15)
    stats={k:{'observations':0,'correct':0,'wrong':0,'flat':0,'signed_index_points':0.0} for k in ('baseline','indicator_filter')}
    j=0
    for i in range(49,len(f)-1):
        t,row=f[i]; nt,nxt=f[i+1]; cutoff=t+timedelta(minutes=5)
        while j<len(s) and s[j][0]+timedelta(minutes=15)<=cutoff: j+=1
        if j<50 or nt!=cutoff or cutoff-(s[j-1][0]+timedelta(minutes=15))>=timedelta(minutes=15): continue
        a=[r for _,r in f[:i+1]]; b=[r for _,r in s[:j]]
        side=_direction(a)
        if not side or side!=_direction(b): continue
        change=side*(float(nxt['close'])-float(nxt['open']))
        for key in ('baseline','indicator_filter'):
            if key=='indicator_filter' and not (_confirmed(a,side) and _confirmed(b,side)): continue
            d=stats[key]; d['observations']+=1; d['correct' if change>0 else 'wrong' if change<0 else 'flat']+=1; d['signed_index_points']+=change
    for d in stats.values():
        d['directional_hit_rate']=d['correct']/d['observations'] if d['observations'] else None
    return {'strategy_build':BUILD,'research_only':True,'automatic_trading':False,'decision':'NO_TRADE','signal_ready':False,'comparison':stats,'historical_source_reconciled':mtf.get('independently_reconciled') is True,'method':'Completed 5m/15m alignment; next contiguous 5m open-to-close index direction; experimental EMA/RSI/MACD filter and positive ATR; no options prices, costs or execution simulation.','strategy_validated':False}
