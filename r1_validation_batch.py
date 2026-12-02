"""Bounded research audit of supplied calendar, listings and closed-trade evidence.
No uploaded metadata is treated as independent provenance or trade authorization.
"""
from datetime import date, datetime
from decimal import Decimal
from r1_reconciliation import _number
from zoneinfo import ZoneInfo
TZ=ZoneInfo('Asia/Kolkata')

def audit_batch(payload, comparison):
    if payload['kind']!='candles':
        return {'broker_fill_match':comparison.get('matched') is True,'broker_provenance_verified':False,'certified':False}
    days={datetime.fromisoformat(r['timestamp']).astimezone(TZ).date().isoformat() for r in payload['primary']} if not comparison.get('error') else set()
    calendar=payload.get('calendar_sessions',[])
    if not isinstance(calendar,list) or len(calendar)>3660: raise ValueError('invalid calendar_sessions')
    for day in calendar:
        if not isinstance(day,str) or date.fromisoformat(day).isoformat()!=day: raise ValueError('invalid calendar date')
    if len(set(calendar))!=len(calendar): raise ValueError('duplicate calendar session')
    expected=set(calendar)
    listings=payload.get('contract_listings',[])
    if not isinstance(listings,list) or len(listings)>10000: raise ValueError('invalid contract_listings')
    covered=set()
    for row in listings:
        if not isinstance(row,dict): raise ValueError('invalid listing')
        day=row['session']; expiry=row['expiry']; date.fromisoformat(day); date.fromisoformat(expiry)
        if row.get('instrument')==payload['instrument'] and day<=expiry: covered.add(day)
    trades=payload.get('closed_trades',[])
    if not isinstance(trades,list) or len(trades)>10000: raise ValueError('invalid closed_trades')
    seen=set(); equity=peak=drawdown=Decimal(0); wins=0; gross_win=gross_loss=Decimal(0); previous=None
    for t in trades:
        if not isinstance(t,dict): raise ValueError('invalid trade')
        k=t['trade_id']; stamp=datetime.fromisoformat(t['exit_timestamp'])
        if not isinstance(k,str) or not k or k in seen or stamp.utcoffset() is None or (previous is not None and stamp<previous): raise ValueError('unique chronological trades required')
        seen.add(k); previous=stamp
        entry,exit,qty,cost=(_number(t[x]) for x in ('entry','exit','quantity','cost'))
        if min(entry,exit,qty)<=0 or qty!=qty.to_integral_value() or cost<0 or t['side'] not in ('CE','PE'): raise ValueError('invalid long option trade')
        pnl=(exit-entry)*qty-cost; equity+=pnl; peak=max(peak,equity); drawdown=max(drawdown,peak-equity)
        wins+=pnl>0; gross_win+=max(pnl,0); gross_loss+=max(-pnl,0)
    return {'calendar_supplied':bool(expected),'missing_sessions':sorted(expected-days),'unexpected_sessions':sorted(days-expected) if expected else [],'calendar_shape_match':bool(expected) and expected==days,'official_calendar_verified':False,'listing_missing_sessions':sorted(days-covered),'listing_shape_match':bool(days) and days<=covered,'historical_listing_verified':False,'performance':{'trade_count':len(trades),'net_pnl':str(equity),'max_closed_trade_drawdown':str(drawdown),'win_rate_pct':round(100*wins/len(trades),2) if trades else None,'profit_factor':str(gross_win/gross_loss) if gross_loss else None,'independent_backtest_verified':False},'certified':False}
