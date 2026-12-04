"""Research acceptance evidence. Never places or reserves a broker order."""
from datetime import datetime, timezone
from strategy40_r1 import IST, stamp, positive
from strategy50_r1 import report as prior
BUILD='R1-build53-broker-audit-ui'

def broker_audit(payload, now):
    # Account-wide conservative count: any execution consumes the research budget.
    # No assumption that an empty trade book proves absence of pending orders.
    base={'status':'TRADE_BOOK_UNVERIFIED','fill_count':None,'order_count':None,'execution_limit_verified':False}
    if not isinstance(payload,dict) or payload.get('status')!='success' or not isinstance(payload.get('data'),list): return base
    rows=payload['data']; orders=set(); trades=set()
    for row in rows:
        if not isinstance(row,dict): return base
        oid,tid=row.get('order_id'),row.get('trade_id')
        if not all(isinstance(x,str) and x.strip() for x in (oid,tid)) or tid in trades: return base
        trades.add(tid); orders.add(oid)
    return dict(base,status='ACCOUNT_FILLS_OBSERVED' if rows else 'EMPTY_TRADE_BOOK_OBSERVED',fill_count=len(trades),order_count=len(orders),observed_at=now.isoformat(),scope='ACCOUNT_WIDE_TRADE_BOOK_ONLY',budget_observed_unused=not rows)

def quote_audit(s,now):
    s=s or {}; q=s.get('quote_diagnostics') or {}; sub=s.get('option_subscription') or {}; chain=s.get('strategy41_chain') or {}; key=s.get('strategy41_resolved_key')
    match=isinstance(key,str) and bool(key) and key==chain.get('instrument_key')==sub.get('instrument_key')
    age=None
    try: age=(now-stamp(q['exchange_timestamp'])).total_seconds()
    except (ValueError,TypeError,KeyError,AttributeError): pass
    return dict(contract_keys_match=match,exchange_timestamp_age_seconds=age,exchange_timestamp_recent=age is not None and 0<=age<=10,exchange_timestamp_provenance_verified=False,websocket_generation_matches=sub.get('depth_current_generation_matches') is True,websocket_depth_displayable=sub.get('depth_safe_to_display') is True,quote_certified=False)

def report(snapshot,opened,now):
    out=prior(snapshot,opened,now); out['build']=BUILD
    out['quote_audit']=quote_audit(snapshot,now) if opened and snapshot is not None else None
    out['broker_audit_endpoint']='/api/strategy52-broker-audit'
    return out
