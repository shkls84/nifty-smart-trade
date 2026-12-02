"""Read-only candle and broker-fill reconciliation primitives. No trade authorization."""
from datetime import datetime
from decimal import Decimal, InvalidOperation

def _number(v):
    if isinstance(v,bool): raise ValueError('boolean number')
    n=Decimal(str(v))
    if not n.is_finite(): raise ValueError('nonfinite number')
    return n

def _rows(rows):
    out={}
    for r in rows:
        t=datetime.fromisoformat(r['timestamp'])
        if t.utcoffset() is None: raise ValueError('timezone required')
        if t in out: raise ValueError('duplicate timestamp')
        o,h,l,c=(_number(r[k]) for k in ('open','high','low','close'))
        if l<=0 or h<max(o,c,l) or l>min(o,c): raise ValueError('invalid OHLC')
        out[t]=(o,h,l,c)
    return out

def compare_candles(primary, reference, tolerance='0.01'):
    try:
        a,b=_rows(primary),_rows(reference); tol=_number(tolerance)
        if tol<0: raise ValueError('negative tolerance')
        common=a.keys() & b.keys()
        mismatches=sum(any(abs(x-y)>tol for x,y in zip(a[t],b[t])) for t in common)
        return {'matched':bool(common) and a.keys()==b.keys() and mismatches==0,'compared':len(common),'missing_reference':len(a.keys()-b.keys()),'missing_primary':len(b.keys()-a.keys()),'mismatches':mismatches,'independent_source_verified':False}
    except (ValueError,TypeError,KeyError,InvalidOperation,AttributeError):
        return {'matched':False,'error':'INVALID_CANDLE_INPUT','independent_source_verified':False}

def compare_fills(expected, actual):
    try:
        keys=('order_id','instrument','side')
        identity=all(isinstance(expected[k],str) and bool(expected[k].strip()) and expected[k]==actual[k] for k in keys)
        q,p=_number(expected['quantity']),_number(expected['price'])
        aq,ap=_number(actual['quantity']),_number(actual['price'])
        return {'matched':identity and q==aq and p==ap and q>0 and p>0 and q==q.to_integral_value() and expected['side'] in ('BUY','SELL'),'broker_provenance_verified':False}
    except (ValueError,TypeError,KeyError,InvalidOperation,AttributeError):
        return {'matched':False,'error':'INVALID_FILL_INPUT','broker_provenance_verified':False}

def live_gates(d):
    f=d.get('frozen_trigger_observation') or {}; q=d.get('quote_diagnostics') or {}
    return {'observation_present':bool(d.get('observation_id')),'candle_freshness':(d.get('candle_freshness') or {}).get('gate_passed') is True,'anchor_match':f.get('anchor_match_observed') is True,'contract_minute_match':f.get('contract_and_minute_match') is True,'quote_reasons_clear':isinstance(q.get('reasons'),list) and not q['reasons'],'no_reported_blockers':d.get('blockers')==[] and f.get('blockers')==[],'no_failure':not d.get('failure_category')}
