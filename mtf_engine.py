"""Research-only, session-aligned aggregation of complete 1-minute exchange API bars."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from indicators import analyze
from candle_quality import audit_candles
IST = ZoneInfo('Asia/Kolkata')

def build_timeframes(raw, now=None):
    now = now or datetime.now(timezone.utc)
    report = audit_candles(raw, 1, now=now)
    bars = report['bars']
    out = {}
    for period in (1,5,15):
        groups = {}
        for b in bars:
            dt = datetime.fromisoformat(b['timestamp']).astimezone(IST)
            if not (dt.weekday()<5 and (9,15)<=(dt.hour,dt.minute)<(15,30)):
                continue
            elapsed = (dt.hour*60+dt.minute)-(9*60+15)
            bucket = elapsed//period
            groups.setdefault((dt.date(),bucket),[]).append(b)
        complete=[]
        for (_,bucket),chunk in sorted(groups.items()):
            if len(chunk)!=period:continue
            stamps=[datetime.fromisoformat(x['timestamp']).astimezone(IST) for x in chunk]
            start=stamps[0]
            expected=start.replace(hour=9,minute=15,second=0,microsecond=0)+timedelta(minutes=bucket*period)
            if start!=expected or any(stamps[i]!=expected+timedelta(minutes=i) for i in range(period)):
                continue
            complete.append({'timestamp':chunk[0]['timestamp'], 'open':chunk[0]['open'],
                'high':max(x['high'] for x in chunk),'low':min(x['low'] for x in chunk),
                'close':chunk[-1]['close'], 'volume':sum(x['volume'] or 0 for x in chunk)})
        metrics=analyze(complete)
        # A trend is only an observation, never a trading decision.
        direction='INSUFFICIENT_DATA'
        if len(complete)>=3:
            recent=[x['close'] for x in complete[-3:]]
            direction='UPWARD' if recent[-1]>recent[0] else ('DOWNWARD' if recent[-1]<recent[0] else 'SIDEWAYS')
        out[str(period)]={'candles':complete,'analysis':metrics,'trend_observation':direction,
            'complete_count':len(complete),'incomplete_groups_excluded':len(groups)-len(complete)}
    return {'timeframes':out,'quality':{k:v for k,v in report.items() if k!='bars'},
        'source':'upstox_rest_intraday_1m_aggregated','independently_reconciled':False,
        'persistence_enabled':False,'research_only':True,'decision':'NO_TRADE','signal_enabled':False}
