"""Cross-session completed candle indicator evidence, fail-closed."""
from datetime import datetime
from zoneinfo import ZoneInfo
from indicators import ema, rsi, macd_components, atr

IST=ZoneInfo('Asia/Kolkata')

def safe_validation_error(exc):
    # No broker URLs, token-bearing messages or raw upstream payloads in reports.
    msg=str(exc)
    if isinstance(exc, ValueError) and msg in ('Invalid isoformat string', 'timezone missing'):
        return msg
    return 'VALIDATION_EXCEPTION_REQUIRES_SERVER_LOG_REVIEW'

def validate_indicator_continuity(sessions, inputs):
    if not all(s.get('one_minute_complete') and s.get('broker_timeframes_reconciled') for s in sessions):
        return {'verified':False,'reason':'INCOMPLETE_OR_UNRECONCILED_SESSION','session_count':len(sessions)}
    if any(not x for x in inputs):
        return {'verified':False,'reason':'MISSING_CANDLE_INPUT'}
    result={}
    for interval in ('1','5','15'):
        rows=[]; seen=set()
        try:
            for session, batch in zip(sessions,inputs):
                for candle in batch[interval]:
                    stamp=datetime.fromisoformat(str(candle['timestamp']).replace('Z','+00:00'))
                    if stamp.tzinfo is None or stamp.astimezone(IST).date().isoformat()!=session['trading_date']:
                        raise ValueError('DATE_OR_TIMEZONE_MISMATCH')
                    if stamp in seen: raise ValueError('DUPLICATE_TIMESTAMP')
                    seen.add(stamp)
                    rows.append((stamp,candle))
            rows.sort(key=lambda item:item[0])
            closes=[float(c['close']) for _,c in rows]
            bars=[c for _,c in rows]
            e9,e21,e50=(ema(closes,p)[-1] for p in (9,21,50))
            r=rsi(closes); m,signal,h=macd_components(closes); a=atr(bars)
            ready=all(v is not None for v in (e9,e21,e50,r,m,signal,h,a))
            result[interval]={'candle_count':len(rows),'indicator_warmup_ready':ready,
                'ema9_ready':e9 is not None,'ema21_ready':e21 is not None,
                'ema50_ready':e50 is not None,'rsi14_ready':r is not None,
                'macd_ready':m is not None and signal is not None and h is not None,
                'atr14_ready':a is not None}
        except (ValueError,TypeError,KeyError,OverflowError) as exc:
            result[interval]={'indicator_warmup_ready':False,'error_type':type(exc).__name__,
                              'reason':'INVALID_CANDLE_INPUT'}
    return {'verified':all(x.get('indicator_warmup_ready') for x in result.values()),
            'timeframes':result,'note':'Warm-up evidence only; no persistence, premium or live-signal certification'}
