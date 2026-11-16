"""Independent broker-timeframe cross-check; strictly diagnostic, fail closed."""
from datetime import datetime,timezone
from mtf_engine import build_timeframes

def _key(bar):
    try:
        dt=datetime.fromisoformat(bar['timestamp'].replace('Z','+00:00'))
        return dt.astimezone(timezone.utc).isoformat() if dt.tzinfo else None
    except (KeyError,ValueError,TypeError,AttributeError):
        return None

def compare_broker_timeframes(one, five, fifteen, tolerance=0.051):
    derived=build_timeframes(one)['timeframes']
    report={}
    for period,broker in (('5',five),('15',fifteen)):
        original={_key(x):x for x in broker if _key(x) is not None}
        expected={_key(x):x for x in derived[period]['candles'] if _key(x) is not None}
        shared=sorted(set(original)&set(expected))
        mismatches=[]
        for stamp in shared:
            a,b=expected[stamp],original[stamp]
            fields=[field for field in ('open','high','low','close') if abs(float(a[field])-float(b[field]))>tolerance]
            if fields:mismatches.append({'timestamp':stamp,'fields':fields})
        # No false success when only a subset overlaps. Broker may provide
        # partial current candle; permit that extra only when it is latest.
        missing=sorted(set(expected)-set(original))
        extras=sorted(set(original)-set(expected))
        allowed_partial=len(extras)==1 and extras[0]>max(expected,default='')
        passed=bool(shared) and not mismatches and not missing and (not extras or allowed_partial)
        report[period]={'status':'MATCH' if passed else 'NOT_RECONCILED',
            'derived_count':len(expected),'broker_count':len(original),'overlap_count':len(shared),
            'missing_broker_bars':len(missing),'unmatched_broker_bars':len(extras),
            'mismatch_count':len(mismatches),'mismatch_examples':mismatches[:5]}
    ok=all(x['status']=='MATCH' for x in report.values())
    return {'status':'RECONCILED' if ok else 'ACTION_REQUIRED',
        'timeframes':report,'independently_reconciled':ok,'history_recovered':False,
        'signal_ready':False,'decision':'NO_TRADE','research_only':True,'automatic_trading':False}
