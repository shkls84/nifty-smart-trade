"""Closed-candle observations only. Never emits executable signals."""
from datetime import datetime
from zoneinfo import ZoneInfo
from mtf_engine import build_timeframes
IST=ZoneInfo('Asia/Kolkata')

def inspect(raw, now=None):
    report=build_timeframes(raw, now=now)
    frames=report['timeframes']; bars=frames['1']['candles']; flags=list(report['quality'].get('quality_flags') or [])
    last=bars[-1] if bars else None
    patterns=[]
    if len(bars)>=2:
        p,c=bars[-2:]
        pb,cb=abs(p['close']-p['open']),abs(c['close']-c['open'])
        if p['close']<p['open'] and c['close']>c['open'] and c['open']<=p['close'] and c['close']>=p['open'] and cb>0:patterns.append('BULLISH_ENGULFING')
        if p['close']>p['open'] and c['close']<c['open'] and c['open']>=p['close'] and c['close']<=p['open'] and cb>0:patterns.append('BEARISH_ENGULFING')
        if c['high']<p['high'] and c['low']>p['low']:patterns.append('INSIDE_BAR')
        span=c['high']-c['low']
        if span>0 and cb/span<0.3 and (min(c['open'],c['close'])-c['low'])/span>=0.6:patterns.append('LOWER_WICK_REJECTION')
        if span>0 and cb/span<0.3 and (c['high']-max(c['open'],c['close']))/span>=0.6:patterns.append('UPPER_WICK_REJECTION')
    day=None; today=[]
    if last:
        day=datetime.fromisoformat(last['timestamp']).astimezone(IST).date()
        today=[b for b in bars if datetime.fromisoformat(b['timestamp']).astimezone(IST).date()==day]
    opening=[b for b in today if (9,15)<=tuple((lambda t:(t.hour,t.minute))(datetime.fromisoformat(b['timestamp']).astimezone(IST)))<(9,30)]
    opening_range={'high':max(b['high'] for b in opening),'low':min(b['low'] for b in opening)} if len(opening)==15 else None
    previous=[b for b in bars if datetime.fromisoformat(b['timestamp']).astimezone(IST).date()!=day] if day else []
    previous_day=max((datetime.fromisoformat(b['timestamp']).astimezone(IST).date() for b in previous),default=None)
    prev=[b for b in previous if datetime.fromisoformat(b['timestamp']).astimezone(IST).date()==previous_day]
    levels={'opening_range_15m':opening_range,'previous_session_high':max((b['high'] for b in prev),default=None),'previous_session_low':min((b['low'] for b in prev),default=None),'vwap':None,'vwap_status':'UNAVAILABLE_INDEX_VOLUME'}
    t5,t15=(frames[str(p)]['trend_observation'] for p in (5,15))
    aligned=t5==t15 and t5 in ('UPWARD','DOWNWARD')
    a=frames['5']['analysis']; atr=a.get('atr14'); close=a.get('last_close'); ema=a.get('ema21')
    phase='UNCLASSIFIED'
    if aligned and atr and atr>0 and close is not None and ema is not None:
        distance=abs(close-ema)/atr
        phase='DEVELOPING' if distance<=1.5 else 'EXTENDED_OBSERVATION'
    return {'status':'OBSERVATION_ONLY' if bars and not flags else 'BLOCKED','instrument_key':'NSE_INDEX|Nifty 50',
      'last_closed':last['timestamp'] if last else None,'closed_count':len(bars), 'patterns':patterns,
      'levels':levels,'trend_alignment':{'five_minute':t5,'fifteen_minute':t15,'aligned':aligned},
      'move_phase':phase,'five_minute_indicators':{k:a.get(k) for k in ('ema9','ema21','ema50','rsi14','macd_line','macd_signal','macd_histogram','atr14')},
      'quality_flags':flags,'futures_volume_status':'NOT_CONNECTED','options_status':'DIAGNOSTICS_ONLY',
      'independently_reconciled':False,'research_only':True,'decision':'NO_TRADE','signal_enabled':False}
